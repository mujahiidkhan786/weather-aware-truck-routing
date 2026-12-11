"""Orchestrates a full analysis: geocode -> routes -> checkpoints -> weather -> risk -> ranking -> persist."""
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.risk_engine.constants import level_key
from apps.risk_engine.services.risk_calculator import assess_checkpoint
from apps.risk_engine.services.route_metrics import MetricCheckpoint, RouteMetrics, compute_route_metrics
from apps.risk_engine.services.route_recommender import RouteSummary, recommend_routes
from apps.routing.providers import geocoding_provider, routing_provider
from apps.routing.services.checkpoint_service import RawCheckpoint, generate_checkpoints
from apps.routing.services.geometry import haversine_miles
from apps.routing.services.routing_service import MODE_LIMITS, RouteCandidate
from apps.routing.services.stops_service import PlannedStop, elapsed_with_stops, plan_stops, total_stop_seconds
from apps.weather.models import WeatherObservation
from apps.weather.providers import weather_provider
from apps.weather.services.weather_service import FetchResult, WeatherReading
from core.exceptions import GeocodingError, UpstreamError

from ..models import Checkpoint, RouteAnalysis, RouteOption

logger = logging.getLogger(__name__)

def truck_disclaimer(mode: str) -> str:
    if mode == "drive":
        return ("Routes come from a passenger-car profile and are NOT truck-specific: bridge clearances, weight "
                "limits and truck-prohibited roads are not considered. Travel times exclude breaks and truck speed limits.")
    return (f"Routes come from Geoapify's '{mode}' routing mode, which applies that mode's fixed vehicle limits "
            f"({MODE_LIMITS.get(mode, 'n/a')}). Your truck's actual dimensions and load weight are not sent to the router, "
            "so route legality (bridges, weight limits) is not verified for your exact vehicle. Travel times exclude breaks.")


@dataclass
class ResolvedLocation:
    label: str
    latitude: float
    longitude: float


@dataclass
class AnalysisRequest:
    origin: dict
    destination: dict
    departure_time: datetime
    load_weight_lbs: int
    checkpoint_interval_miles: int
    vehicle_mode: str = "truck"
    include_stops: bool = False


@dataclass
class _EvaluatedCheckpoint:
    raw: RawCheckpoint
    eta: datetime
    reading: WeatherReading
    risk: object


def resolve_location(data: dict) -> ResolvedLocation:
    if data.get("latitude") is not None and data.get("longitude") is not None:
        return ResolvedLocation(data["label"], data["latitude"], data["longitude"])
    found = geocoding_provider().geocode(data["label"])
    return ResolvedLocation(found.label, found.latitude, found.longitude)


def evaluate_route(
    candidate: RouteCandidate, departure: datetime, load_lbs: float, interval: int, series_by_key: dict,
    stops: list[PlannedStop] | None = None,
) -> tuple[list[_EvaluatedCheckpoint], RouteMetrics]:
    weather = weather_provider()
    raws = generate_checkpoints(candidate.coordinates, candidate.cumulative_miles, candidate.cumulative_seconds, interval)
    evaluated = []
    for raw in raws:
        # ETA = departure + cumulative travel time (+ any rest/fuel stops completed before this point)
        eta = departure + timedelta(seconds=elapsed_with_stops(raw.eta_offset_seconds, stops or []))
        reading = weather.reading_at(series_by_key.get(weather.coord_key(raw.latitude, raw.longitude)), eta)
        risk = assess_checkpoint(reading.wind_mph, reading.rain_in_per_hr, reading.snow_in_per_hr, load_lbs)
        evaluated.append(_EvaluatedCheckpoint(raw, eta, reading, risk))
    metrics = compute_route_metrics(
        [MetricCheckpoint(e.raw.distance_miles, e.risk.overall_risk) for e in evaluated], candidate.distance_miles
    )
    return evaluated, metrics


@dataclass
class ComputedAnalysis:
    """Everything produced by the (slow, I/O-bound) compute step; persisted separately."""

    request: AnalysisRequest
    origin: ResolvedLocation
    destination: ResolvedLocation
    candidates: list
    evaluations: list
    names: list
    recommendation: object
    warnings: list
    stops: list = None  # per-route list[PlannedStop] (empty lists when stops were not requested)


def _same_place(qs, prefix: str, loc: ResolvedLocation):
    tol = 1e-4  # ~11 m
    return qs.filter(**{
        f"{prefix}_lat__range": (loc.latitude - tol, loc.latitude + tol),
        f"{prefix}_lon__range": (loc.longitude - tol, loc.longitude + tol),
    })


def find_recent_analysis(request: AnalysisRequest, origin: ResolvedLocation, destination: ResolvedLocation) -> RouteAnalysis | None:
    """Reuse an identical analysis created moments ago instead of repeating routing + weather work."""
    if settings.ANALYSIS_REUSE_SECONDS <= 0:
        return None
    qs = RouteAnalysis.objects.filter(
        created_at__gte=timezone.now() - timedelta(seconds=settings.ANALYSIS_REUSE_SECONDS),
        departure_time=request.departure_time, load_weight_lbs=request.load_weight_lbs,
        checkpoint_interval_miles=request.checkpoint_interval_miles, no_travel_policy=settings.NO_TRAVEL_RANKING_POLICY,
        vehicle_mode=request.vehicle_mode, include_stops=request.include_stops,
    )
    qs = _same_place(_same_place(qs, "origin", origin), "destination", destination)
    return qs.prefetch_related("routes__checkpoints__weather").first()


def compute_analysis(request: AnalysisRequest, origin: ResolvedLocation, destination: ResolvedLocation) -> ComputedAnalysis:
    """Pure compute (external I/O, no database writes) — the unit a background worker would run."""
    if haversine_miles((origin.longitude, origin.latitude), (destination.longitude, destination.latitude)) < 0.1:
        raise GeocodingError("Origin and destination resolve to the same place.")
    weather = weather_provider()

    search = routing_provider().find_routes(
        (origin.longitude, origin.latitude), (destination.longitude, destination.latitude), vehicle_mode=request.vehicle_mode
    )
    warnings = list(search.notes)

    # One batched, de-duplicated weather fetch for every checkpoint of every route.
    per_route_raw = [
        generate_checkpoints(c.coordinates, c.cumulative_miles, c.cumulative_seconds, request.checkpoint_interval_miles)
        for c in search.routes
    ]
    fetched: FetchResult = weather.fetch_series([(r.latitude, r.longitude) for raws in per_route_raw for r in raws])
    if fetched.series and all(s is None for s in fetched.series.values()):
        raise fetched.error if isinstance(fetched.error, UpstreamError) else UpstreamError(
            "Weather forecast data is currently unavailable."
        )
    if fetched.failed_keys:
        warnings.append(
            f"Forecast data could not be retrieved for {len(fetched.failed_keys)} checkpoint location(s); "
            "those stretches are marked as unknown rather than low risk."
        )

    stops = [
        plan_stops(c.coordinates, c.cumulative_miles, c.cumulative_seconds) if request.include_stops else []
        for c in search.routes
    ]
    evaluations = [
        evaluate_route(c, request.departure_time, request.load_weight_lbs, request.checkpoint_interval_miles, fetched.series, s)
        for c, s in zip(search.routes, stops)
    ]
    beyond = sum(1 for ev, _ in evaluations for e in ev if not e.reading.available and e.reading.note and "horizon" in e.reading.note)
    if beyond:
        warnings.append(
            f"{beyond} checkpoint ETA(s) fall outside the {settings.WEATHER_FORECAST_DAYS}-day forecast horizon "
            "and have no weather data."
        )
    if request.include_stops:
        warnings.append(
            "Rest breaks and fuel stops are a simplified US property-carrying hours-of-service simulation "
            "(30-min break after 8 h driving, 10-h rest at the 11-h driving / 14-h window limits, fuel stops about every "
            f"{settings.FUEL_STOP_INTERVAL_MILES:g} mi). It is a planning aid, not a compliance tool; ETAs and weather include these stops."
        )
    warnings.append(truck_disclaimer(request.vehicle_mode))

    names = [f"Route {i + 1}" for i in range(len(search.routes))]
    summaries = [
        RouteSummary(str(i), names[i], evaluations[i][1], (search.routes[i].duration_seconds + total_stop_seconds(stops[i])) / 60)
        for i in range(len(search.routes))
    ]
    recommendation = recommend_routes(summaries, settings.NO_TRAVEL_RANKING_POLICY)
    return ComputedAnalysis(request, origin, destination, search.routes, evaluations, names, recommendation, warnings, stops)


def persist_analysis(c: ComputedAnalysis) -> RouteAnalysis:
    request, origin, destination, recommendation = c.request, c.origin, c.destination, c.recommendation
    ids_placeholder = [str(i) for i in range(len(c.candidates))]
    rank_of = {item["route_id"]: item["rank"] for item in recommendation.ranking}

    with transaction.atomic():
        analysis = RouteAnalysis.objects.create(
            origin_label=origin.label, origin_lat=origin.latitude, origin_lon=origin.longitude,
            destination_label=destination.label, destination_lat=destination.latitude, destination_lon=destination.longitude,
            departure_time=request.departure_time, load_weight_lbs=request.load_weight_lbs,
            checkpoint_interval_miles=request.checkpoint_interval_miles, no_travel_policy=recommendation.policy,
            vehicle_mode=request.vehicle_mode, include_stops=request.include_stops, warnings=c.warnings,
        )
        real_ids = {}
        for i, candidate in enumerate(c.candidates):
            evaluated, metrics = c.evaluations[i]
            route_stops = c.stops[i] if c.stops else []
            total_seconds = candidate.duration_seconds + total_stop_seconds(route_stops)
            option = RouteOption.objects.create(
                analysis=analysis, index=i + 1, name=c.names[i], rank=rank_of[ids_placeholder[i]],
                is_recommended=recommendation.recommended_route_id == ids_placeholder[i],
                provider_profile=candidate.profile,
                geometry=[[round(x, 5), round(y, 5)] for x, y in candidate.coordinates],
                distance_miles=candidate.distance_miles, duration_seconds=total_seconds,
                arrival_time=request.departure_time + timedelta(seconds=total_seconds),
                eta_method=candidate.eta_method,
                stops=[_stop_dict(s, request.departure_time) for s in route_stops],
                low_miles=metrics.low_miles, moderate_miles=metrics.moderate_miles, high_miles=metrics.high_miles,
                severe_miles=metrics.severe_miles, no_travel_miles=metrics.no_travel_miles,
                unknown_miles=metrics.unknown_miles, average_risk=metrics.average_risk,
            )
            real_ids[ids_placeholder[i]] = str(option.id)
            checkpoints = Checkpoint.objects.bulk_create(
                [
                    Checkpoint(
                        route=option, sequence=e.raw.sequence, latitude=e.raw.latitude, longitude=e.raw.longitude,
                        distance_miles=e.raw.distance_miles, eta=e.eta, is_origin=e.raw.is_origin,
                        is_destination=e.raw.is_destination, wind_risk=level_key(e.risk.wind_risk),
                        rain_risk=level_key(e.risk.rain_risk), snow_risk=level_key(e.risk.snow_risk),
                        load_adjusted_wind_risk=level_key(e.risk.load_adjusted_wind_risk),
                        overall_risk=level_key(e.risk.overall_risk), load_rule=e.risk.load_rule or "",
                    )
                    for e in evaluated
                ]
            )
            WeatherObservation.objects.bulk_create(
                [
                    WeatherObservation(
                        checkpoint=cp, available=e.reading.available, forecast_time=e.reading.valid_time,
                        wind_mph=e.reading.wind_mph, rain_in_per_hr=e.reading.rain_in_per_hr,
                        snow_in_per_hr=e.reading.snow_in_per_hr, note=e.reading.note or "",
                    )
                    for cp, e in zip(checkpoints, evaluated)
                ]
            )
        analysis.recommendation = _recommendation_dict(recommendation, real_ids)
        analysis.save(update_fields=["recommendation"])
    return analysis


def analyze(request: AnalysisRequest) -> tuple[RouteAnalysis, bool]:
    """Resolve -> (reuse | compute -> persist). Returns (analysis, reused)."""
    origin = resolve_location(request.origin)
    destination = resolve_location(request.destination)
    existing = find_recent_analysis(request, origin, destination)
    if existing is not None:
        return existing, True
    return persist_analysis(compute_analysis(request, origin, destination)), False


def _stop_dict(s: PlannedStop, departure: datetime) -> dict:
    start = departure + timedelta(seconds=s.driving_seconds + s.delay_before_seconds)
    return {
        "kind": s.kind, "reason": s.reason, "latitude": round(s.latitude, 5), "longitude": round(s.longitude, 5),
        "distance_miles": round(s.distance_miles, 1), "arrive": start.isoformat(),
        "depart": (start + timedelta(seconds=s.duration_seconds)).isoformat(),
        "duration_minutes": round(s.duration_seconds / 60, 1),
    }


def _recommendation_dict(rec, id_map: dict) -> dict:
    def remap(items):
        return [{**it, "route_id": id_map[it["route_id"]]} for it in items]

    return {
        "recommended_route_id": id_map.get(rec.recommended_route_id),
        "policy": rec.policy,
        "reason": rec.reason,
        "ranking": remap(rec.ranking),
        "risk_comparison": remap(rec.risk_comparison),
        "time_comparison": remap(rec.time_comparison),
        "warnings": rec.warnings,
    }
