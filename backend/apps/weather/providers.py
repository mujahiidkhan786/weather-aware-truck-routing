"""Contract a weather provider module must satisfy (see settings.WEATHER_PROVIDER).

Default implementation: Open-Meteo in `services/weather_service.py`.
Required: `coord_key(lat, lon)`, `fetch_series(points) -> FetchResult` (batched, de-duplicated, cached,
failures reported in `failed_keys` rather than raised) and `reading_at(series, when) -> WeatherReading`
(returns `available=False` outside the forecast horizon; never extrapolates). Units: mph and inches/hour.
"""
from datetime import datetime
from typing import Protocol

from core.providers import load_provider

from .services.weather_service import FetchResult, WeatherReading


class WeatherProvider(Protocol):
    def coord_key(self, lat: float, lon: float) -> tuple[float, float]: ...
    def fetch_series(self, points: list[tuple[float, float]]) -> FetchResult: ...
    def reading_at(self, series, when: datetime) -> WeatherReading: ...


def weather_provider() -> WeatherProvider:
    return load_provider("WEATHER_PROVIDER")
