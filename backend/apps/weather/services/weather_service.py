"""Open-Meteo integration.

Units are requested directly from the API (wind: mph, precipitation/snowfall: inches), so no
silent conversion happens here. Open-Meteo's hourly `rain` and `snowfall` values are the totals
for the PRECEDING hour, i.e. already an hourly intensity (inches/hour) — they are never summed.

Hour selection for an arrival time T (hours are labelled by their END time in Open-Meteo):
  * wind_speed_10m is instantaneous  -> the nearest hourly step.
  * rain / snowfall are preceding-hour totals -> the hour whose window (h-1, h] contains T (ceil).
"""
import logging
import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone

from django.conf import settings
from django.core.cache import cache

from core.exceptions import UpstreamError
from core.http import get_json

logger = logging.getLogger(__name__)

BATCH_SIZE = 50  # locations per request (keeps the GET URL well under length limits)
HOURLY_VARS = "wind_speed_10m,rain,snowfall"
COORD_DECIMALS = 2  # ~1.1 km: nearby checkpoints share one forecast series


@dataclass(frozen=True)
class HourlySeries:
    start_epoch: int  # UTC epoch seconds of the first hourly label
    wind_mph: tuple
    rain_in_per_hr: tuple
    snow_in_per_hr: tuple

    @property
    def hours(self) -> int:
        return len(self.wind_mph)


@dataclass(frozen=True)
class WeatherReading:
    available: bool
    wind_mph: float | None = None
    rain_in_per_hr: float | None = None
    snow_in_per_hr: float | None = None
    valid_time: datetime | None = None  # forecast hour the wind value belongs to
    note: str | None = None


@dataclass
class FetchResult:
    series: dict = field(default_factory=dict)  # key -> HourlySeries | None
    failed_keys: set = field(default_factory=set)
    error: Exception | None = None


def coord_key(lat: float, lon: float) -> tuple[float, float]:
    return (round(lat, COORD_DECIMALS), round(lon, COORD_DECIMALS))


def _cache_key(key: tuple[float, float]) -> str:
    return f"openmeteo:v1:{key[0]:.{COORD_DECIMALS}f}:{key[1]:.{COORD_DECIMALS}f}"


def _parse_location(payload: dict) -> HourlySeries | None:
    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    if not times:
        return None
    n = len(times)

    def column(name: str) -> tuple:
        col = hourly.get(name) or [None] * n
        return tuple(col) if len(col) == n else tuple([None] * n)

    return HourlySeries(int(times[0]), column("wind_speed_10m"), column("rain"), column("snowfall"))


def _request_batch(batch: list[tuple[float, float]]):
    """One batched Open-Meteo request. Returns a list of per-location payloads, or the exception."""
    params = {
        "latitude": ",".join(f"{k[0]:.{COORD_DECIMALS}f}" for k in batch),
        "longitude": ",".join(f"{k[1]:.{COORD_DECIMALS}f}" for k in batch),
        "hourly": HOURLY_VARS,
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "GMT",
        "timeformat": "unixtime",
        "past_days": 1,
        "forecast_days": settings.WEATHER_FORECAST_DAYS,
    }
    try:
        data = get_json(settings.OPEN_METEO_BASE_URL, params, service="Open-Meteo")
    except UpstreamError as exc:
        return exc
    payloads = data if isinstance(data, list) else [data]
    if len(payloads) != len(batch):
        return UpstreamError("Open-Meteo returned an unexpected number of locations.")
    return payloads


def fetch_series(points: list[tuple[float, float]]) -> FetchResult:
    """Fetch hourly series for (lat, lon) points. De-duplicates by rounded coordinate, uses the
    cache, and batches the remainder into as few requests as possible."""
    result = FetchResult()
    wanted = list(dict.fromkeys(coord_key(lat, lon) for lat, lon in points))
    missing = []
    for key in wanted:
        cached = cache.get(_cache_key(key))
        if cached is not None:
            result.series[key] = cached
        else:
            missing.append(key)

    batches = [missing[i : i + BATCH_SIZE] for i in range(0, len(missing), BATCH_SIZE)]
    # Batches are independent HTTP calls: run them concurrently (cache access stays on this thread).
    workers = max(1, min(settings.WEATHER_MAX_WORKERS, len(batches)))
    if workers > 1:
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="openmeteo") as pool:
            outcomes = list(pool.map(_request_batch, batches))
    else:
        outcomes = [_request_batch(b) for b in batches]

    for batch, outcome in zip(batches, outcomes):
        if isinstance(outcome, Exception):
            logger.warning("Open-Meteo batch of %s locations failed: %s", len(batch), getattr(outcome, "message", outcome))
            result.error = outcome
            result.failed_keys.update(batch)
            result.series.update({key: None for key in batch})
            continue
        for key, payload in zip(batch, outcome):
            series = _parse_location(payload)
            result.series[key] = series
            if series is not None:
                cache.set(_cache_key(key), series, settings.WEATHER_CACHE_TTL_SECONDS)
            else:
                result.failed_keys.add(key)
    return result


def _value(column: tuple, index: int) -> float | None:
    if 0 <= index < len(column):
        v = column[index]
        return None if v is None else float(v)
    return None


def reading_at(series: HourlySeries | None, when: datetime) -> WeatherReading:
    """Weather at an arrival time. Never extrapolates beyond the forecast horizon."""
    if series is None:
        return WeatherReading(False, note="Forecast unavailable for this location.")
    offset_hours = (when.astimezone(timezone.utc).timestamp() - series.start_epoch) / 3600.0
    near_idx, ceil_idx = round(offset_hours), math.ceil(offset_hours)
    if near_idx < 0 or ceil_idx >= series.hours:
        return WeatherReading(False, note="Arrival time is outside the available forecast horizon.")
    wind = _value(series.wind_mph, near_idx)
    rain = _value(series.rain_in_per_hr, ceil_idx)
    snow = _value(series.snow_in_per_hr, ceil_idx)
    if wind is None and rain is None and snow is None:
        return WeatherReading(False, note="Forecast values are missing for this time.")
    valid = datetime.fromtimestamp(series.start_epoch + near_idx * 3600, tz=timezone.utc)
    note = "Some forecast variables are missing." if None in (wind, rain, snow) else None
    return WeatherReading(True, wind, rain, snow, valid, note)
