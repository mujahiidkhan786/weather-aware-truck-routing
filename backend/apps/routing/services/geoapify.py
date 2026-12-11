"""Shared Geoapify helpers (key access, base URL, status -> exception mapping)."""
from django.conf import settings

from core.exceptions import ConfigurationError


def api_key() -> str:
    if not settings.GEOAPIFY_API_KEY:
        raise ConfigurationError("GEOAPIFY_API_KEY is not configured on the server.")
    return settings.GEOAPIFY_API_KEY


def url(path: str) -> str:
    return f"{settings.GEOAPIFY_BASE_URL.rstrip('/')}{path}"


def key_rejected() -> ConfigurationError:
    return ConfigurationError("Geoapify rejected the API key (check GEOAPIFY_API_KEY and its allowed IPs).")
