"""Integración con Google Maps Geocoding API."""
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"


class GeocodingError(Exception):
    pass


def geocode(address: str) -> dict:
    """Devuelve {'latitude', 'longitude', 'formatted_address'} para una dirección."""
    if not settings.GOOGLE_MAPS_API_KEY:
        raise GeocodingError("GOOGLE_MAPS_API_KEY no está configurada.")
    try:
        resp = requests.get(
            GEOCODE_URL,
            params={"address": address, "key": settings.GOOGLE_MAPS_API_KEY, "region": "cl"},
            timeout=8,
        )
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Error consultando Google Maps: %s", exc)
        raise GeocodingError("No se pudo contactar a Google Maps.") from exc

    if data.get("status") != "OK" or not data.get("results"):
        raise GeocodingError(f"Dirección no encontrada ({data.get('status')}).")

    result = data["results"][0]
    loc = result["geometry"]["location"]
    return {
        "latitude": loc["lat"],
        "longitude": loc["lng"],
        "formatted_address": result.get("formatted_address", ""),
    }
