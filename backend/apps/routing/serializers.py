from django.conf import settings
from rest_framework import serializers


class LocationInputSerializer(serializers.Serializer):
    """A location chosen from autocomplete (label + coordinates) or free text (label only)."""

    label = serializers.CharField(max_length=300)
    latitude = serializers.FloatField(required=False, min_value=-90, max_value=90)
    longitude = serializers.FloatField(required=False, min_value=-180, max_value=180)

    def validate(self, attrs):
        if ("latitude" in attrs) != ("longitude" in attrs):
            raise serializers.ValidationError("Provide both latitude and longitude, or neither.")
        return attrs


class GeocodeQuerySerializer(serializers.Serializer):
    q = serializers.CharField(min_length=2, max_length=200)


class SuggestionSerializer(serializers.Serializer):
    label = serializers.CharField()
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()


def allowed_intervals() -> tuple[int, ...]:
    return settings.ALLOWED_CHECKPOINT_INTERVALS
