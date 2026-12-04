from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework_simplejwt.views import (
    TokenBlacklistView,
    TokenObtainPairView,
    TokenRefreshView,
)

from places.views import (
    GoogleCallbackView,
    GoogleLoginView,
    GoogleTokenView,
    RegisterView,
)


def health(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("", health),
    path("admin/", admin.site.urls),
    # Autenticación
    path("api/auth/register/", RegisterView.as_view(), name="register"),
    path("api/auth/token/", TokenObtainPairView.as_view(), name="token_obtain"),
    path("api/auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/auth/google/login/", GoogleLoginView.as_view(), name="google_login"),
    path("api/auth/google/callback/", GoogleCallbackView.as_view(), name="google_callback"),
    path("api/auth/google/", GoogleTokenView.as_view(), name="google_token"),
    path("api/auth/logout/", TokenBlacklistView.as_view(), name="logout"),
    # Recursos
    path("api/", include("places.urls")),
    # Documentación
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]
