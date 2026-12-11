"""Geospatial helpers: great-circle distance, distance-indexed polyline lookup, offsets."""
import math
from bisect import bisect_right

EARTH_RADIUS_MILES = 3958.7613
METERS_PER_MILE = 1609.344

Coord = tuple[float, float]  # (lon, lat) — GeoJSON order


def haversine_miles(a: Coord, b: Coord) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(min(1.0, math.sqrt(h)))


def cumulative_miles(coords: list[Coord]) -> list[float]:
    """cum[i] = miles along the polyline from coords[0] to coords[i]."""
    cum = [0.0]
    for prev, cur in zip(coords, coords[1:]):
        cum.append(cum[-1] + haversine_miles(prev, cur))
    return cum


def interpolate_along(coords: list[Coord], cum_miles: list[float], target: float, values: list[float] | None = None):
    """Position (and optional interpolated per-vertex value) at `target` miles along the line."""
    target = min(max(target, 0.0), cum_miles[-1])
    i = min(bisect_right(cum_miles, target) - 1, len(coords) - 2)
    seg = cum_miles[i + 1] - cum_miles[i]
    frac = 0.0 if seg <= 0 else (target - cum_miles[i]) / seg
    lon = coords[i][0] + (coords[i + 1][0] - coords[i][0]) * frac
    lat = coords[i][1] + (coords[i + 1][1] - coords[i][1]) * frac
    value = None
    if values is not None:
        value = values[i] + (values[i + 1] - values[i]) * frac
    return (lon, lat), value


def bearing_degrees(a: Coord, b: Coord) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    y = math.sin(lon2 - lon1) * math.cos(lat2)
    x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(lon2 - lon1)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def destination_point(origin: Coord, bearing_deg: float, miles: float) -> Coord:
    lon1, lat1 = math.radians(origin[0]), math.radians(origin[1])
    brg, ang = math.radians(bearing_deg), miles / EARTH_RADIUS_MILES
    lat2 = math.asin(math.sin(lat1) * math.cos(ang) + math.cos(lat1) * math.sin(ang) * math.cos(brg))
    lon2 = lon1 + math.atan2(math.sin(brg) * math.sin(ang) * math.cos(lat1), math.cos(ang) - math.sin(lat1) * math.sin(lat2))
    return ((math.degrees(lon2) + 540) % 360 - 180, math.degrees(lat2))


def overlap_fraction(a: list[Coord], b: list[Coord], tolerance_miles: float = 0.5, samples: int = 60) -> float:
    """Fraction of `a` (sampled) lying within `tolerance_miles` of line `b` (b is densified, then grid-bucketed
    so each lookup only inspects nearby cells instead of every vertex)."""
    cum_a = cumulative_miles(a)
    cum_b = cumulative_miles(b)
    if cum_a[-1] == 0 or cum_b[-1] == 0:
        return 1.0
    step = max(tolerance_miles / 2, cum_b[-1] / 4000)
    b_pts = [interpolate_along(b, cum_b, d)[0] for d in _frange(0, cum_b[-1], step)] + [b[-1]]
    cell = tolerance_miles / 69.0 * 1.5  # degrees; >= tolerance in latitude, widened for safety
    mean_lat = sum(p[1] for p in b_pts) / len(b_pts)
    lon_scale = max(math.cos(math.radians(mean_lat)), 0.2)

    def cell_of(p: Coord) -> tuple[int, int]:
        return (int(p[0] * lon_scale // cell), int(p[1] // cell))

    grid: dict[tuple[int, int], list[Coord]] = {}
    for q in b_pts:
        grid.setdefault(cell_of(q), []).append(q)

    near = 0
    for k in range(samples + 1):
        p, _ = interpolate_along(a, cum_a, cum_a[-1] * k / samples)
        cx, cy = cell_of(p)
        if any(haversine_miles(p, q) <= tolerance_miles
               for dx in (-1, 0, 1) for dy in (-1, 0, 1) for q in grid.get((cx + dx, cy + dy), ())):
            near += 1
    return near / (samples + 1)


def _frange(start: float, stop: float, step: float):
    x = start
    while x < stop:
        yield x
        x += step
