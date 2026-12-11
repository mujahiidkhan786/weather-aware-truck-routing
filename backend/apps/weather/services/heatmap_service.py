"""Corridor forecast grid for the heatmap.

Sample points are REAL forecast locations: the route's checkpoints (evenly thinned on very long trips so the
whole route stays covered within HEATMAP_MAX_POINTS) plus points offset
perpendicular to the route (both sides) at a coarser spacing, to give the corridor some width.
Each point carries the actual hourly forecast for hour offsets 0..48 from departure. Any
smoothing between points is purely a map-rendering effect and is labelled as such in the UI.
"""
from datetime import datetime, timedelta

from django.conf import settings

from apps.routing.services.geometry import bearing_degrees, destination_point

from ..providers import weather_provider

CORRIDOR_SPACING_MILES = 25.0


def _thin(checkpoint_coords: list[tuple[float, float, float]], limit: int) -> list[tuple[float, float, float]]:
    """Evenly thin checkpoints to at most `limit`, always keeping origin and destination.

    Long trips at a short interval have more checkpoints than the point budget; cutting the list
    off would leave the end of the corridor without a heatmap, so the whole route is subsampled.
    """
    n = len(checkpoint_coords)
    if n <= limit or limit < 2:
        return checkpoint_coords
    picks = sorted({round(i * (n - 1) / (limit - 1)) for i in range(limit)})
    return [checkpoint_coords[i] for i in picks]


def build_sample_points(checkpoint_coords: list[tuple[float, float, float]]) -> list[dict]:
    """checkpoint_coords: (lat, lon, distance_miles) ordered along the route."""
    max_points = settings.HEATMAP_MAX_POINTS
    # Route points take at most ~60% of the budget so there is always room for corridor width.
    on_route = _thin(checkpoint_coords, max(2, int(max_points * 0.6)))
    points = [{"lat": lat, "lon": lon, "kind": "checkpoint", "distance_miles": d} for lat, lon, d in on_route]
    if len(on_route) < 2:
        return points
    total = on_route[-1][2]
    half_width = settings.HEATMAP_CORRIDOR_HALF_WIDTH_MILES
    budget = max(0, max_points - len(points))
    spacing = max(CORRIDOR_SPACING_MILES, total * 2 / budget if budget else total)
    next_at = spacing / 2
    for i in range(1, len(on_route) - 1):
        if len(points) + 2 > max_points:
            break
        lat, lon, d = on_route[i]
        if d < next_at:
            continue
        next_at = d + spacing
        prev_lat, prev_lon, _ = on_route[i - 1]
        nxt_lat, nxt_lon, _ = on_route[i + 1]
        heading = bearing_degrees((prev_lon, prev_lat), (nxt_lon, nxt_lat))
        for side in (-90, 90):
            lon2, lat2 = destination_point((lon, lat), (heading + side) % 360, half_width)
            points.append({"lat": lat2, "lon": lon2, "kind": "corridor", "distance_miles": d})
    return points


def build_forecast(checkpoint_coords: list[tuple[float, float, float]], departure: datetime) -> dict:
    weather = weather_provider()
    points = build_sample_points(checkpoint_coords)
    fetched = weather.fetch_series([(p["lat"], p["lon"]) for p in points])
    hours = settings.HEATMAP_HOURS
    times = [(departure + timedelta(hours=h)) for h in range(hours + 1)]

    out_points = []
    available_hours = [False] * (hours + 1)
    for p in points:
        series = fetched.series.get(weather.coord_key(p["lat"], p["lon"]))
        wind, rain, snow = [], [], []
        for h, when in enumerate(times):
            r = weather.reading_at(series, when)
            wind.append(None if not r.available or r.wind_mph is None else round(r.wind_mph, 1))
            rain.append(None if not r.available or r.rain_in_per_hr is None else round(r.rain_in_per_hr, 3))
            snow.append(None if not r.available or r.snow_in_per_hr is None else round(r.snow_in_per_hr, 3))
            if r.available:
                available_hours[h] = True
        out_points.append({**p, "lat": round(p["lat"], 5), "lon": round(p["lon"], 5),
                           "distance_miles": round(p["distance_miles"], 2),
                           "wind_mph": wind, "rain_in_per_hr": rain, "snow_in_per_hr": snow})
    return {
        "hours": hours,
        "departure_time": departure,
        "times": times,
        "available_hours": available_hours,
        "points": out_points,
        "units": {"wind": "mph", "rain": "in/hr", "snow": "in/hr"},
        "forecast_horizon_days": settings.WEATHER_FORECAST_DAYS,
        "failed_locations": len(fetched.failed_keys),
    }
