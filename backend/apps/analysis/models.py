import uuid

from django.db import models

RISK_CHOICES = [(k, k.replace("_", " ").title()) for k in ("low", "moderate", "high", "severe", "no_travel")]


class RouteAnalysis(models.Model):
    """One user request: origin/destination/departure/load plus the recommendation outcome."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    origin_label = models.CharField(max_length=300)
    origin_lat = models.FloatField()
    origin_lon = models.FloatField()
    destination_label = models.CharField(max_length=300)
    destination_lat = models.FloatField()
    destination_lon = models.FloatField()
    departure_time = models.DateTimeField()
    load_weight_lbs = models.PositiveIntegerField()
    checkpoint_interval_miles = models.PositiveSmallIntegerField()
    vehicle_mode = models.CharField(max_length=30, default="truck", help_text="Routing provider vehicle mode.")
    include_stops = models.BooleanField(default=False, help_text="Rest breaks / fuel stops were added to ETAs.")
    no_travel_policy = models.CharField(max_length=30, default="strict_spec")
    recommendation = models.JSONField(default=dict, help_text="Ranking, reason, comparisons and warnings.")
    warnings = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "route analyses"
        indexes = [models.Index(fields=["created_at"], name="analysis_created_idx")]

    def __str__(self) -> str:
        return f"{self.origin_label} → {self.destination_label} ({self.departure_time:%Y-%m-%d %H:%M})"


class RouteOption(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    analysis = models.ForeignKey(RouteAnalysis, on_delete=models.CASCADE, related_name="routes")
    index = models.PositiveSmallIntegerField(help_text="1-based presentation order (fastest first).")
    name = models.CharField(max_length=40)
    rank = models.PositiveSmallIntegerField(null=True, blank=True)
    is_recommended = models.BooleanField(default=False)
    provider_profile = models.CharField(max_length=100)
    geometry = models.JSONField(help_text="GeoJSON LineString coordinates [[lon, lat], ...].")
    distance_miles = models.FloatField()
    duration_seconds = models.FloatField()
    arrival_time = models.DateTimeField()
    eta_method = models.CharField(max_length=30)
    stops = models.JSONField(default=list, help_text="Planned rest/fuel stops (empty unless requested).")
    low_miles = models.FloatField(default=0)
    moderate_miles = models.FloatField(default=0)
    high_miles = models.FloatField(default=0)
    severe_miles = models.FloatField(default=0)
    no_travel_miles = models.FloatField(default=0)
    unknown_miles = models.FloatField(default=0)
    average_risk = models.FloatField(null=True, blank=True)

    class Meta:
        ordering = ["index"]
        constraints = [models.UniqueConstraint(fields=["analysis", "index"], name="uniq_route_index_per_analysis")]

    @property
    def has_no_travel(self) -> bool:
        return self.no_travel_miles > 0


class Checkpoint(models.Model):
    route = models.ForeignKey(RouteOption, on_delete=models.CASCADE, related_name="checkpoints")
    sequence = models.PositiveIntegerField()
    latitude = models.FloatField()
    longitude = models.FloatField()
    distance_miles = models.FloatField()
    eta = models.DateTimeField()
    is_origin = models.BooleanField(default=False)
    is_destination = models.BooleanField(default=False)
    wind_risk = models.CharField(max_length=10, choices=RISK_CHOICES, null=True, blank=True)
    rain_risk = models.CharField(max_length=10, choices=RISK_CHOICES, null=True, blank=True)
    snow_risk = models.CharField(max_length=10, choices=RISK_CHOICES, null=True, blank=True)
    load_adjusted_wind_risk = models.CharField(max_length=10, choices=RISK_CHOICES, null=True, blank=True)
    overall_risk = models.CharField(max_length=10, choices=RISK_CHOICES, null=True, blank=True)
    load_rule = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["sequence"]
        constraints = [models.UniqueConstraint(fields=["route", "sequence"], name="uniq_checkpoint_sequence")]
