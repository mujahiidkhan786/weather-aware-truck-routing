from datetime import datetime, timedelta, timezone

import pytest
import responses
from django.conf import settings
from django.core.cache import cache

from apps.weather.services.weather_service import HourlySeries, coord_key, fetch_series, reading_at
from core.exceptions import UpstreamError, UpstreamRateLimited

T0 = datetime(2026, 1, 15, 0, 0, tzinfo=timezone.utc)
EPOCH = int(T0.timestamp())


def series(n=48, wind=10.0, rain=0.0, snow=0.0):
    return HourlySeries(EPOCH, tuple([wind] * n), tuple([rain] * n), tuple([snow] * n))


def om_payload(n=48, wind=12.0, rain=0.2, snow=0.0):
    return {"hourly": {"time": [EPOCH + 3600 * i for i in range(n)], "wind_speed_10m": [wind] * n,
                       "rain": [rain] * n, "snowfall": [snow] * n}}


def test_reading_uses_value_at_arrival_hour():
    s = HourlySeries(EPOCH, (10, 20, 30, 40), (0.0, 0.1, 0.2, 0.3), (0, 0, 0, 0))
    r = reading_at(s, T0 + timedelta(hours=2))
    assert (r.wind_mph, r.rain_in_per_hr) == (30, 0.2)


def test_wind_nearest_hour_precip_uses_covering_hour():
    s = HourlySeries(EPOCH, (10, 20, 30, 40), (0.0, 0.1, 0.2, 0.3), (0, 0, 0, 0))
    r = reading_at(s, T0 + timedelta(hours=1, minutes=20))
    assert r.wind_mph == 20  # nearest hour (1)
    assert r.rain_in_per_hr == 0.2  # window (1h, 2h] contains 1h20m -> hour label 2


def test_different_arrival_times_give_different_weather():
    s = HourlySeries(EPOCH, tuple(range(0, 48)), (0.0,) * 48, (0.0,) * 48)
    assert reading_at(s, T0 + timedelta(hours=3)).wind_mph != reading_at(s, T0 + timedelta(hours=9)).wind_mph


def test_timezone_aware_conversion():
    est = timezone(timedelta(hours=-5))
    s = HourlySeries(EPOCH, tuple(range(48)), (0.0,) * 48, (0.0,) * 48)
    assert reading_at(s, T0.astimezone(est) + timedelta(hours=4)).wind_mph == 4


def test_outside_horizon_is_unavailable_not_extrapolated():
    s = series(n=24)
    after = reading_at(s, T0 + timedelta(hours=30))
    before = reading_at(s, T0 - timedelta(hours=5))
    assert not after.available and "horizon" in after.note
    assert not before.available and before.wind_mph is None


def test_missing_values_handled():
    s = HourlySeries(EPOCH, (None, 10), (None, None), (None, None))
    assert not reading_at(s, T0).available
    partial = HourlySeries(EPOCH, (10, 10), (None, None), (0.0, 0.0))
    r = reading_at(partial, T0)
    assert r.available and r.wind_mph == 10 and r.rain_in_per_hr is None and r.note


def test_no_series_is_unavailable():
    assert not reading_at(None, T0).available


@responses.activate
def test_batches_and_deduplicates_and_requests_correct_units():
    cache.clear()
    pts = [(40.0 + i * 0.001, -100.0) for i in range(5)]  # all round to same 2-decimal key except drift
    pts += [(41.0, -101.0), (41.001, -101.001)]  # duplicate once rounded
    responses.add(responses.GET, settings.OPEN_METEO_BASE_URL, json=[om_payload(), om_payload()])
    result = fetch_series(pts)
    assert len(responses.calls) == 1  # one batched request
    q = responses.calls[0].request.params
    assert q["wind_speed_unit"] == "mph" and q["precipitation_unit"] == "inch" and q["timeformat"] == "unixtime"
    assert "rain" in q["hourly"] and "snowfall" in q["hourly"] and "wind_speed_10m" in q["hourly"]
    assert len(q["latitude"].split(",")) == 2 == len(set(coord_key(*p) for p in pts))
    assert not result.failed_keys


@responses.activate
def test_more_than_batch_size_splits_requests():
    pts = [(30.0 + i * 0.1, -90.0) for i in range(120)]
    responses.add_callback(
        responses.GET, settings.OPEN_METEO_BASE_URL,
        callback=lambda req: (200, {}, __import__("json").dumps([om_payload()] * len(req.params["latitude"].split(",")))),
    )
    result = fetch_series(pts)
    assert len(responses.calls) == 3  # 50 + 50 + 20
    assert len(result.series) == 120


@responses.activate
def test_single_location_response_is_a_dict():
    responses.add(responses.GET, settings.OPEN_METEO_BASE_URL, json=om_payload())
    assert fetch_series([(40.0, -100.0)]).series[(40.0, -100.0)].hours == 48


@responses.activate
def test_caching_avoids_second_call(settings):
    from django.test import override_settings
    with override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "t1"}}):
        from django.core.cache import cache as c
        c.clear()
        responses.add(responses.GET, settings.OPEN_METEO_BASE_URL, json=om_payload())
        fetch_series([(40.0, -100.0)])
        fetch_series([(40.001, -100.001)])  # same rounded key
        assert len(responses.calls) == 1
        c.clear()


@responses.activate
def test_transient_failure_is_retried_then_succeeds():
    responses.add(responses.GET, settings.OPEN_METEO_BASE_URL, status=503)
    responses.add(responses.GET, settings.OPEN_METEO_BASE_URL, json=om_payload())
    assert fetch_series([(40.0, -100.0)]).series[(40.0, -100.0)] is not None
    assert len(responses.calls) == 2


@responses.activate
def test_persistent_failure_marks_locations_failed():
    responses.add(responses.GET, settings.OPEN_METEO_BASE_URL, status=500)
    result = fetch_series([(40.0, -100.0)])
    assert result.failed_keys and isinstance(result.error, UpstreamError)
    assert result.series[(40.0, -100.0)] is None


@responses.activate
def test_rate_limit_reported():
    responses.add(responses.GET, settings.OPEN_METEO_BASE_URL, status=429, headers={"Retry-After": "1"})
    result = fetch_series([(40.0, -100.0)])
    assert isinstance(result.error, UpstreamRateLimited)


@responses.activate
def test_timeout_is_handled():
    import requests
    responses.add(responses.GET, settings.OPEN_METEO_BASE_URL, body=requests.Timeout())
    result = fetch_series([(40.0, -100.0)])
    assert isinstance(result.error, UpstreamError)
