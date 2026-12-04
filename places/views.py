import logging

from django.contrib.auth import get_user_model
from django.core import signing
from django.http import HttpResponseRedirect
from django.urls import reverse
from guardian.shortcuts import assign_perm, get_objects_for_user, remove_perm
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from . import google_oauth
from .models import Place
from .permissions import PlaceObjectPermission
from .serializers import PlaceSerializer, RegisterSerializer, ShareSerializer
from .services.google_maps import GeocodingError, geocode

User = get_user_model()
logger = logging.getLogger(__name__)


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


STATE_SALT = "google-oauth-state"


def _redirect_uri(request):
    from django.conf import settings
    return settings.GOOGLE_REDIRECT_URI or request.build_absolute_uri(
        reverse("google_callback")
    )


def _jwt_response(user):
    refresh = RefreshToken.for_user(user)
    return Response({
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": {"id": user.id, "username": user.username, "email": user.email},
    })


class GoogleLoginView(APIView):
    """Paso 1: redirige al usuario a la pantalla de acceso de Google."""
    permission_classes = [AllowAny]

    def get(self, request):
        if not google_oauth.is_configured():
            return Response({"detail": "Google OAuth no está configurado."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        state = signing.dumps({"k": "login"}, salt=STATE_SALT)
        return HttpResponseRedirect(
            google_oauth.build_auth_url(_redirect_uri(request), state)
        )


class GoogleCallbackView(APIView):
    """Paso 2: Google vuelve aquí con ?code=...; se entrega el JWT de la API."""
    permission_classes = [AllowAny]

    def get(self, request):
        if not google_oauth.is_configured():
            return Response({"detail": "Google OAuth no está configurado."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        if request.query_params.get("error"):
            return Response({"detail": "Acceso cancelado en Google."},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            signing.loads(request.query_params.get("state", ""),
                          salt=STATE_SALT, max_age=600)
        except signing.BadSignature:
            return Response({"detail": "Parámetro state inválido o vencido."},
                            status=status.HTTP_400_BAD_REQUEST)
        code = request.query_params.get("code")
        if not code:
            return Response({"detail": "Falta el parámetro code."},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            id_token = google_oauth.exchange_code(code, _redirect_uri(request))
            info = google_oauth.verify_id_token(id_token)
        except google_oauth.GoogleAuthError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_401_UNAUTHORIZED)
        return _jwt_response(google_oauth.get_or_create_user(info))


class GoogleTokenView(APIView):
    """Alternativa para un frontend: recibe {"id_token": "..."} de Google."""
    permission_classes = [AllowAny]

    def post(self, request):
        if not google_oauth.is_configured():
            return Response({"detail": "Google OAuth no está configurado."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        id_token = request.data.get("id_token")
        if not id_token:
            return Response({"detail": "Falta id_token."},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            info = google_oauth.verify_id_token(id_token)
        except google_oauth.GoogleAuthError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_401_UNAUTHORIZED)
        return _jwt_response(google_oauth.get_or_create_user(info))


class PlaceViewSet(viewsets.ModelViewSet):
    serializer_class = PlaceSerializer
    permission_classes = [IsAuthenticated, PlaceObjectPermission]

    def get_queryset(self):
        # Solo los lugares sobre los que el usuario tiene permiso de lectura
        return get_objects_for_user(self.request.user, "places.view_place", Place)

    def _apply_geocoding(self, serializer):
        """Geocodifica la dirección; si Google falla, guarda igual sin coordenadas."""
        try:
            return geocode(serializer.validated_data["address"])
        except GeocodingError as exc:
            logger.info("Geocodificación omitida: %s", exc)
            return {}

    def perform_create(self, serializer):
        place = serializer.save(owner=self.request.user, **self._apply_geocoding(serializer))
        for perm in ("view_place", "change_place", "delete_place"):
            assign_perm(perm, self.request.user, place)

    def perform_update(self, serializer):
        extra = {}
        if "address" in serializer.validated_data:
            extra = self._apply_geocoding(serializer)
        serializer.save(**extra)

    @action(detail=True, methods=["post"])
    def share(self, request, pk=None):
        """Comparte el lugar con otro usuario (solo el dueño)."""
        place = self.get_object()
        if place.owner != request.user:
            return Response({"detail": "Solo el dueño puede compartir."},
                            status=status.HTTP_403_FORBIDDEN)
        ser = ShareSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            target = User.objects.get(username=ser.validated_data["username"])
        except User.DoesNotExist:
            return Response({"detail": "Usuario no encontrado."},
                            status=status.HTTP_404_NOT_FOUND)
        assign_perm("view_place", target, place)
        if ser.validated_data["can_edit"]:
            assign_perm("change_place", target, place)
        else:
            remove_perm("change_place", target, place)
        return Response({"detail": f"Lugar compartido con {target.username}."})
