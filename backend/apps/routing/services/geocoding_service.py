"""Geoapify Geocoding (address autocomplete) — used for suggestions and for resolving free text."""
import hashlib
from dataclasses import asdict, dataclass

from django.conf import settings
from django.core.cache import cache

from core.exceptions import GeocodingError
from core.http import get_json

from . import geoapify


@dataclass(frozen=True)
class GeocodedLocation:
    label: str
    latitude: float
    longitude: float

    def as_dict(self) -> dict:
        return asdict(self)


def _parse_result(item: dict) -> GeocodedLocation | None:
    """Accepts a `format=json` result or a GeoJSON feature's properties."""
    props = item.get("properties", item)
    lat, lon = props.get("lat"), props.get("lon")
    if lat is None or lon is None:
        coords = (item.get("geometry") or {}).get("coordinates") or []
        if len(coords) < 2:
            return None
        lon, lat = coords[0], coords[1]
    label = props.get("formatted") or ", ".join(p for p in (props.get("address_line1"), props.get("address_line2")) if p)
    return GeocodedLocation(label=label or f"{float(lat):.4f}, {float(lon):.4f}", latitude=float(lat), longitude=float(lon))


def search_locations(query: str, limit: int = 5) -> list[GeocodedLocation]:
    query = query.strip()
    if len(query) < 2:
        return []
    key = geoapify.api_key()
    digest = hashlib.sha1(query.lower().encode()).hexdigest()
    cache_key = f"geocode:v2:{settings.GEOCODING_COUNTRY}:{limit}:{digest}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    params = {"text": query, "limit": limit, "format": "json", "apiKey": key}
    if settings.GEOCODING_COUNTRY:
        params["filter"] = f"countrycode:{settings.GEOCODING_COUNTRY.replace(' ', '')}"
    data = get_json(
        geoapify.url("/v1/geocode/autocomplete"), params, service="Geoapify Geocoding",
        status_errors={401: geoapify.key_rejected, 403: geoapify.key_rejected},
    )
    items = data.get("results") or data.get("features") or []
    results = [loc for loc in (_parse_result(i) for i in items) if loc]
    if results:  # never cache empty answers
        cache.set(cache_key, results, settings.GEOCODE_CACHE_TTL_SECONDS)
    return results


def geocode(query: str) -> GeocodedLocation:
    results = search_locations(query, limit=1)
    if not results:
        raise GeocodingError(f"Could not find a location matching “{query.strip()}”.")
    return results[0]
