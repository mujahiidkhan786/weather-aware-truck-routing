"""Geoapify Routing: gather up to N *distinct* real routes with per-step timing.

The Routing API returns ONE route per request (there is no documented "alternatives" parameter), so alternatives
are obtained by asking for different route variants — `type` = balanced / short / less_maneuvers, then
`avoid` = highways / tolls — and discarding any route that duplicates one already collected.
Nothing is invented: if fewer than N distinct routes exist, fewer are returned and the shortfall is reported.
"""
import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from django.conf import settings
from django.core.cache import cache

from core.exceptions import ApiError, RoutingError
from core.http import get_json

from . import geoapify
from .geometry import Coord, cumulative_miles, haversine_miles, overlap_fraction

logger = logging.getLogger(__name__)

VEHICLE_MODES = ("truck", "heavy_truck", "medium_truck", "light_truck", "truck_dangerous_goods", "long_truck", "drive")
# Fixed vehicle limits Geoapify documents per mode (max weight t / max height m) — shown to users, never sent.
MODE_LIMITS = {
    "drive": "passenger car", "light_truck": "3.5 t / 3.2 m", "medium_truck": "7.5 t / 4.1 m", "truck": "22 t / 4.1 m",
    "heavy_truck": "40 t / 4.1 m", "truck_dangerous_goods": "22 t / 4.1 m", "long_truck": "22 t / 4.1 m, up to 34 m long",
}


@dataclass
class RouteCandidate:
    coordinates: list[Coord]
    distance_miles: float  # length of the geometry (used for checkpoint placement)
    duration_seconds: float  # provider's estimated driving time
    cumulative_seconds: list[float]  # provider time at each geometry vertex (same length as coordinates)
    eta_method: str  # "segment_annotations" (per-step times) | "proportional_distance"
    profile: str  # e.g. "truck/balanced" — which variant produced it
    cumulative_miles: list[float] = field(default_factory=list)


@dataclass
class RouteSearchResult:
    routes: list[RouteCandidate]
    notes: list[str]


def route_variants() -> list[dict]:
    variants = [{"type": t} for t in settings.GEOAPIFY_ROUTE_TYPES]
    variants += [{"type": "balanced", "avoid": a} for a in settings.GEOAPIFY_EXTRA_AVOID]
    return variants


def variant_label(mode: str, variant: dict) -> str:
    return f"{mode}/{variant['type']}" + (f"/avoid-{variant['avoid']}" if variant.get("avoid") else "")


def _flatten(feature: dict) -> tuple[list[Coord], list[tuple[int, list[dict]]]]:
    """Concatenate leg geometries -> (coords, [(leg_base_index, steps)])."""
    geometry = feature.get("geometry") or {}
    legs_geo = geometry.get("coordinates") or []
    if geometry.get("type") == "LineString":
        legs_geo = [legs_geo]
    legs_props = (feature.get("properties") or {}).get("legs") or []
    flat: list[Coord] = []
    legs: list[tuple[int, list[dict]]] = []
    for i, leg in enumerate(legs_geo):
        pts = [(float(p[0]), float(p[1])) for p in leg]
        if not pts:
            continue
        drop = 1 if flat and flat[-1] == pts[0] else 0  # legs share their joint vertex
        base = len(flat) - drop
        flat.extend(pts[drop:])
        steps = legs_props[i].get("steps", []) if i < len(legs_props) else []
        legs.append((base, steps))
    return flat, legs


def _cumulative_seconds(flat: list[Coord], legs, total_seconds: float) -> tuple[list[float], str]:
    """Time at every vertex from step `time`/`from_index`/`to_index`; time inside a step is split by distance."""
    n = len(flat)
    cum: list[float | None] = [None] * n
    cum[0] = 0.0
    t = 0.0
    ok = True
    for base, steps in legs:
        for step in steps:
            a, b, secs = base + int(step.get("from_index", 0)), base + int(step.get("to_index", 0)), float(step.get("time") or 0)
            if b <= a or b >= n:
                t += secs
                continue
            dists = [haversine_miles(flat[i], flat[i + 1]) for i in range(a, b)]
            total = sum(dists)
            acc = 0.0
            for k, i in enumerate(range(a, b)):
                acc += dists[k]
                cum[i + 1] = t + secs * (acc / total if total > 0 else (k + 1) / (b - a))
            t += secs
    if any(v is None for v in cum) or any(y < x for x, y in zip(cum, cum[1:])) or not cum[-1]:
        ok = False
    if ok:
        scale = total_seconds / cum[-1]  # reconcile rounding with the route's reported time
        return [c * scale for c in cum], "segment_annotations"
    cm = cumulative_miles(flat)
    total_m = cm[-1] or 1.0
    return [total_seconds * d / total_m for d in cm], "proportional_distance"


def _parse_feature(feature: dict, label: str) -> RouteCandidate | None:
    flat, legs = _flatten(feature)
    if len(flat) < 2:
        return None
    cm = cumulative_miles(flat)
    if cm[-1] <= 0:
        return None
    props = feature.get("properties") or {}
    duration = float(props.get("time") or 0) or sum(float(s.get("time") or 0) for _, steps in legs for s in steps)
    if duration <= 0:
        return None
    cum_seconds, method = _cumulative_seconds(flat, legs, duration)
    return RouteCandidate(flat, cm[-1], duration, cum_seconds, method, label, cm)


def _is_duplicate(candidate: RouteCandidate, existing: list[RouteCandidate]) -> bool:
    for other in existing:
        if abs(candidate.distance_miles - other.distance_miles) / max(other.distance_miles, 1e-6) > 0.15:
            continue  # clearly different length -> not the same route
        a_in_b = overlap_fraction(candidate.coordinates, other.coordinates)
        b_in_a = overlap_fraction(other.coordinates, candidate.coordinates)
        if min(a_in_b, b_in_a) >= settings.ROUTE_DUPLICATE_OVERLAP:
            return True
    return False


def _fetch_variant(mode: str, variant: dict, waypoints: str) -> RouteCandidate | None:
    """One Routing request (cached; only successful answers are cached). None = provider found no route."""
    label = variant_label(mode, variant)
    key = f"route:v2:{label}:{waypoints}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    params = {"waypoints": waypoints, "mode": mode, "type": variant["type"], "format": "geojson", "apiKey": geoapify.api_key()}
    if variant.get("avoid"):
        params["avoid"] = variant["avoid"]
    data = get_json(
        geoapify.url("/v1/routing"), params, service="Geoapify Routing",
        status_errors={400: RoutingError, 404: RoutingError, 401: geoapify.key_rejected, 403: geoapify.key_rejected},
    )
    features = data.get("features") or []
    candidate = _parse_feature(features[0], label) if features else None
    if candidate:
        cache.set(key, candidate, settings.ROUTING_CACHE_TTL_SECONDS)
    return candidate


def _safe_fetch(args):
    try:
        return _fetch_variant(*args)
    except ApiError as exc:
        return exc


def find_routes(origin: Coord, destination: Coord, wanted: int | None = None, vehicle_mode: str | None = None) -> RouteSearchResult:
    """origin/destination are (lon, lat). Returns up to `wanted` distinct routes; never duplicates or invents routes."""
    geoapify.api_key()  # fail fast when unconfigured
    wanted = wanted or settings.ROUTE_ALTERNATIVES
    mode = vehicle_mode or settings.GEOAPIFY_ROUTING_MODE
    waypoints = f"lonlat:{origin[0]:.5f},{origin[1]:.5f}|lonlat:{destination[0]:.5f},{destination[1]:.5f}"
    variants = route_variants()
    collected: list[RouteCandidate] = []
    errors: list[ApiError] = []
    tried = 0

    def absorb(outcomes) -> None:
        for outcome in outcomes:
            if isinstance(outcome, ApiError):
                errors.append(outcome)
            elif outcome is not None and not _is_duplicate(outcome, collected):
                collected.append(outcome)

    # First wave in parallel (≤ wanted requests); extra variants one at a time only while still short.
    first = variants[:wanted]
    with ThreadPoolExecutor(max_workers=max(1, len(first))) as pool:
        absorb(pool.map(_safe_fetch, [(mode, v, waypoints) for v in first]))
    tried = len(first)
    for v in variants[wanted:]:
        if len(collected) >= wanted:
            break
        absorb([_safe_fetch((mode, v, waypoints))])
        tried += 1

    if not collected:
        raise errors[0] if errors else RoutingError()
    notes = []
    if errors:
        notes.append(f"{len(errors)} route variant request(s) failed; the routes shown come from the variants that succeeded.")
    if len(collected) < wanted:
        notes.append(
            f"Geoapify returned only {len(collected)} distinct route{'s' if len(collected) != 1 else ''} for this trip "
            f"after trying {tried} route variants ({wanted} were requested). Duplicates are not shown."
        )
    collected.sort(key=lambda r: r.duration_seconds)  # fastest first so "Route 1" is predictable
    return RouteSearchResult(collected[:wanted], notes)
