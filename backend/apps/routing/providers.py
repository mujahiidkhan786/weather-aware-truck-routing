"""Contracts a routing / geocoding provider module must satisfy (see settings.ROUTING_PROVIDER, GEOCODING_PROVIDER).

The default implementations are Geoapify: `services/routing_service.py` and `services/geocoding_service.py`.
To add another provider, create a module exposing the same functions and point the setting at it.
"""
from typing import Protocol

from core.providers import load_provider

from .services.geocoding_service import GeocodedLocation
from .services.routing_service import RouteSearchResult


class RoutingProvider(Protocol):
    def find_routes(self, origin: tuple[float, float], destination: tuple[float, float], wanted: int | None = None, vehicle_mode: str | None = None) -> RouteSearchResult:
        """origin/destination are (lon, lat). Return up to `wanted` DISTINCT real routes (RouteCandidate with
        per-vertex cumulative_seconds); never duplicate or invent routes. `vehicle_mode` is a provider routing mode
        such as 'truck'."""


class GeocodingProvider(Protocol):
    def search_locations(self, query: str, limit: int = 5) -> list[GeocodedLocation]: ...
    def geocode(self, query: str) -> GeocodedLocation: ...


def routing_provider() -> RoutingProvider:
    return load_provider("ROUTING_PROVIDER")


def geocoding_provider() -> GeocodingProvider:
    return load_provider("GEOCODING_PROVIDER")
