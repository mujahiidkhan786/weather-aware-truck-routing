from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from apps.routing.serializers import LocationInputSerializer
from apps.routing.services.routing_service import VEHICLE_MODES
from apps.weather.models import WeatherObservation

from .models import Checkpoint, RouteAnalysis, RouteOption


class AnalyzeRequestSerializer(serializers.Serializer):
    origin = LocationInputSerializer()
    destination = LocationInputSerializer()
    departure_time = serializers.DateTimeField(help_text="ISO-8601 with timezone offset, e.g. 2026-01-15T08:00:00Z")
    load_weight_lbs = serializers.IntegerField(min_value=1, max_value=200_000)
    checkpoint_interval_miles = serializers.IntegerField(required=False)
    vehicle_mode = serializers.ChoiceField(choices=VEHICLE_MODES, required=False, help_text="Routing mode; defaults to GEOAPIFY_ROUTING_MODE.")
    include_stops = serializers.BooleanField(required=False, default=False, help_text="Add simulated rest breaks and fuel stops to ETAs.")

    def validate_departure_time(self, value):
        if timezone.is_naive(value):
            raise serializers.ValidationError("Departure time must include a timezone offset.")
        now = timezone.now()
        if value < now - timedelta(hours=24):
            raise serializers.ValidationError("Departure time cannot be more than 24 hours in the past.")
        if value > now + timedelta(days=settings.WEATHER_FORECAST_DAYS - 1):
            raise serializers.ValidationError(
                f"Departure time must be within the {settings.WEATHER_FORECAST_DAYS - 1}-day forecast window."
            )
        return value

    def validate_checkpoint_interval_miles(self, value):
        if value not in settings.ALLOWED_CHECKPOINT_INTERVALS:
            raise serializers.ValidationError(f"Must be one of {list(settings.ALLOWED_CHECKPOINT_INTERVALS)}.")
        return value

    def validate(self, attrs):
        attrs.setdefault("checkpoint_interval_miles", settings.DEFAULT_CHECKPOINT_INTERVAL)
        attrs.setdefault("vehicle_mode", settings.GEOAPIFY_ROUTING_MODE)
        o, d = attrs["origin"], attrs["destination"]
        same_label = o["label"].strip().lower() == d["label"].strip().lower()
        same_point = (
            "latitude" in o and "latitude" in d
            and abs(o["latitude"] - d["latitude"]) < 1e-5 and abs(o["longitude"] - d["longitude"]) < 1e-5
        )
        if same_label or same_point:
            raise serializers.ValidationError({"destination": "Destination must differ from the origin."})
        return attrs


class WeatherSerializer(serializers.ModelSerializer):
    class Meta:
        model = WeatherObservation
        fields = ["available", "forecast_time", "wind_mph", "rain_in_per_hr", "snow_in_per_hr", "note"]


class CheckpointSerializer(serializers.ModelSerializer):
    weather = WeatherSerializer(read_only=True)

    class Meta:
        model = Checkpoint
        fields = [
            "id", "sequence", "latitude", "longitude", "distance_miles", "eta", "is_origin", "is_destination",
            "weather", "wind_risk", "rain_risk", "snow_risk", "load_adjusted_wind_risk", "overall_risk", "load_rule",
        ]


class RouteSummarySerializer(serializers.ModelSerializer):
    duration_minutes = serializers.SerializerMethodField()
    risk_miles = serializers.SerializerMethodField()
    has_no_travel = serializers.BooleanField(read_only=True)
    stop_minutes = serializers.SerializerMethodField()

    class Meta:
        model = RouteOption
        fields = [
            "id", "analysis", "index", "name", "rank", "is_recommended", "provider_profile", "distance_miles",
            "duration_minutes", "stop_minutes", "arrival_time", "eta_method", "risk_miles", "average_risk", "has_no_travel",
        ]

    def get_stop_minutes(self, obj) -> float:
        return round(sum(s.get("duration_minutes", 0) for s in obj.stops), 1)

    def get_duration_minutes(self, obj) -> float:
        return round(obj.duration_seconds / 60, 1)

    def get_risk_miles(self, obj) -> dict:
        return {
            "low": round(obj.low_miles, 2), "moderate": round(obj.moderate_miles, 2), "high": round(obj.high_miles, 2),
            "severe": round(obj.severe_miles, 2), "no_travel": round(obj.no_travel_miles, 2),
            "unknown": round(obj.unknown_miles, 2),
        }


class RouteDetailSerializer(RouteSummarySerializer):
    geometry = serializers.JSONField()
    stops = serializers.JSONField()

    class Meta(RouteSummarySerializer.Meta):
        fields = RouteSummarySerializer.Meta.fields + ["geometry", "stops"]


class RouteFullSerializer(RouteDetailSerializer):
    checkpoints = CheckpointSerializer(many=True, read_only=True)

    class Meta(RouteDetailSerializer.Meta):
        fields = RouteDetailSerializer.Meta.fields + ["checkpoints"]


class AnalysisSerializer(serializers.ModelSerializer):
    routes = RouteFullSerializer(many=True, read_only=True)
    origin = serializers.SerializerMethodField()
    destination = serializers.SerializerMethodField()
    limitations = serializers.SerializerMethodField()

    class Meta:
        model = RouteAnalysis
        fields = [
            "id", "origin", "destination", "departure_time", "load_weight_lbs", "checkpoint_interval_miles",
            "vehicle_mode", "include_stops", "created_at", "routes", "recommendation", "warnings", "limitations",
        ]

    def get_origin(self, obj) -> dict:
        return {"label": obj.origin_label, "latitude": obj.origin_lat, "longitude": obj.origin_lon}

    def get_destination(self, obj) -> dict:
        return {"label": obj.destination_label, "latitude": obj.destination_lat, "longitude": obj.destination_lon}

    def get_limitations(self, obj) -> list[str]:
        return [w for w in obj.warnings if w.startswith("Routes come from")]


class AnalysisListSerializer(serializers.ModelSerializer):
    origin = serializers.CharField(source="origin_label")
    destination = serializers.CharField(source="destination_label")
    route_count = serializers.IntegerField(read_only=True)  # annotated in the view (no N+1)

    class Meta:
        model = RouteAnalysis
        fields = ["id", "origin", "destination", "departure_time", "load_weight_lbs", "checkpoint_interval_miles",
                  "created_at", "route_count"]
