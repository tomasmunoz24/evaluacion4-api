"""Integración con Google OAuth 2.0 (Iniciar sesión con Google)."""
import logging
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.contrib.auth import get_user_model

logger = logging.getLogger(__name__)

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
VALID_ISSUERS = ("accounts.google.com", "https://accounts.google.com")

User = get_user_model()


class GoogleAuthError(Exception):
    pass


def is_configured() -> bool:
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)


def build_auth_url(redirect_uri: str, state: str) -> str:
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    return f"{AUTH_URL}?{urlencode(params)}"


def exchange_code(code: str, redirect_uri: str) -> str:
    """Cambia el código de autorización por un id_token."""
    try:
        resp = requests.post(
            TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=8,
        )
    except requests.RequestException as exc:
        logger.warning("Error contactando a Google: %s", exc)
        raise GoogleAuthError("No se pudo contactar a Google.") from exc
    if resp.status_code != 200 or "id_token" not in resp.json():
        raise GoogleAuthError("Google rechazó el código de autorización.")
    return resp.json()["id_token"]


def verify_id_token(id_token: str) -> dict:
    """Valida el id_token con Google y comprueba que sea para esta aplicación."""
    try:
        resp = requests.get(TOKENINFO_URL, params={"id_token": id_token}, timeout=8)
    except requests.RequestException as exc:
        raise GoogleAuthError("No se pudo contactar a Google.") from exc
    if resp.status_code != 200:
        raise GoogleAuthError("Token de Google inválido.")
    data = resp.json()
    if data.get("aud") != settings.GOOGLE_CLIENT_ID:
        raise GoogleAuthError("El token no corresponde a esta aplicación.")
    if data.get("iss") not in VALID_ISSUERS:
        raise GoogleAuthError("Emisor del token inválido.")
    if str(data.get("email_verified")).lower() != "true":
        raise GoogleAuthError("El correo de Google no está verificado.")
    return data


def get_or_create_user(info: dict):
    """Busca al usuario por correo; si no existe, lo crea sin contraseña."""
    email = info["email"].lower()
    user = User.objects.filter(email__iexact=email).first()
    if user:
        return user
    base = email.split("@")[0][:140] or "usuario"
    username, n = base, 1
    while User.objects.filter(username=username).exists():
        n += 1
        username = f"{base}{n}"
    user = User.objects.create_user(
        username=username,
        email=email,
        first_name=info.get("given_name", "")[:150],
        last_name=info.get("family_name", "")[:150],
    )  # sin password -> contraseña inutilizable
    return user
