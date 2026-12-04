import logging

from django.contrib.auth import get_user_model
from guardian.shortcuts import assign_perm, get_objects_for_user, remove_perm
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .models import Place
from .permissions import PlaceObjectPermission
from .serializers import PlaceSerializer, RegisterSerializer, ShareSerializer
from .services.google_maps import GeocodingError, geocode

User = get_user_model()
logger = logging.getLogger(__name__)


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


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
