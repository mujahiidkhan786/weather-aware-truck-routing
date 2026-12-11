from django.db import models


class WeatherObservation(models.Model):
    """Forecast conditions used for one checkpoint (normalised units: mph and inches/hour)."""

    checkpoint = models.OneToOneField("analysis.Checkpoint", on_delete=models.CASCADE, related_name="weather")
    available = models.BooleanField(default=False)
    forecast_time = models.DateTimeField(null=True, blank=True, help_text="Forecast hour the values belong to (UTC).")
    wind_mph = models.FloatField(null=True, blank=True)
    rain_in_per_hr = models.FloatField(null=True, blank=True)
    snow_in_per_hr = models.FloatField(null=True, blank=True)
    note = models.CharField(max_length=200, blank=True)
    source = models.CharField(max_length=40, default="open-meteo")

    def __str__(self) -> str:
        return f"Weather@{self.checkpoint_id} wind={self.wind_mph} rain={self.rain_in_per_hr} snow={self.snow_in_per_hr}"
