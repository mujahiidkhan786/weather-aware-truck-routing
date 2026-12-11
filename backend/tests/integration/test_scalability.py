"""Caching, request reuse, provider swapping, query counts."""
import re
import sys
import types
from datetime import timedelta

import pytest
import responses
from django.conf import settings as dj_settings
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.routing.services import geocoding_service
from apps.routing.services.routing_service import find_routes
from tests.helpers import GEOCODE_URL, ROUTING_URL, ga_route, geocode_json, mock_routing
from tests.integration.test_api import URL, meteo_callback, payload

LOCMEM = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "scalability-tests"}}


@pytest.fixture
def real_cache(settings):
    settings.CACHES = LOCMEM
    cache.clear()
    yield
    cache.clear()


@responses.activate
def test_directions_responses_are_cached(real_cache):
    calls = []
    mock_routing([ga_route(0.0), ga_route(0.6), ga_route(1.2)], calls)
    first = find_routes((-100, 40), (-98, 40))
    second = find_routes((-100, 40), (-98, 40))
    assert len(first.routes) == len(second.routes) == 3
    assert len(calls) == 3  # three variants fetched once; the second search is served entirely from cache


@responses.activate
def test_failed_directions_are_not_cached(real_cache):
    responses.add(responses.GET, ROUTING_URL, status=500)
    with pytest.raises(Exception):
        find_routes((-100, 40), (-98, 40))
    responses.reset()
    mock_routing([ga_route(0.0)])
    assert len(find_routes((-100, 40), (-98, 40)).routes) == 1  # the failure was not cached


@responses.activate
def test_geocoding_is_cached_but_empty_results_are_not(real_cache):
    url = GEOCODE_URL
    responses.add(responses.GET, url, json=geocode_json("Dallas, TX", 32.8, -96.8))
    geocoding_service.search_locations("Dallas")
    geocoding_service.search_locations("  dallas ")  # normalised: same key
    assert len(responses.calls) == 1
    responses.replace(responses.GET, url, json={"results": []})
    geocoding_service.search_locations("nowhere-ville")
    geocoding_service.search_locations("nowhere-ville")
    assert len(responses.calls) == 3  # empty answer re-queried


@pytest.mark.django_db
@responses.activate
def test_identical_analysis_is_reused_without_new_upstream_calls():
    mock_routing([ga_route(0.0), ga_route(0.6)])
    responses.add_callback(responses.GET, dj_settings.OPEN_METEO_BASE_URL, callback=meteo_callback())
    body = payload(departure_time=(timezone.now() + timedelta(hours=3)).isoformat())
    c = APIClient()
    first = c.post(URL, body, format="json")
    calls = len(responses.calls)
    second = c.post(URL, body, format="json")
    assert first.status_code == 201 and first["X-Analysis-Reused"] == "false"
    assert second.status_code == 200 and second["X-Analysis-Reused"] == "true"
    assert second.json()["id"] == first.json()["id"] and len(second.json()["routes"]) == 2
    assert len(responses.calls) == calls  # nothing re-fetched
    # a different load weight is a different analysis
    third = c.post(URL, {**body, "load_weight_lbs": 20000}, format="json")
    assert third.status_code == 201 and third.json()["id"] != first.json()["id"]


@pytest.mark.django_db
@responses.activate
def test_reuse_can_be_disabled(settings):
    settings.ANALYSIS_REUSE_SECONDS = 0
    mock_routing([ga_route(0.0)])
    responses.add_callback(responses.GET, dj_settings.OPEN_METEO_BASE_URL, callback=meteo_callback())
    body = payload(departure_time=(timezone.now() + timedelta(hours=3)).isoformat())
    c = APIClient()
    assert c.post(URL, body, format="json").status_code == 201
    assert c.post(URL, body, format="json").status_code == 201


@pytest.mark.django_db
@responses.activate
def test_history_list_uses_constant_queries(settings):
    settings.ANALYSIS_REUSE_SECONDS = 0
    mock_routing([ga_route(0.0), ga_route(0.6)])
    responses.add_callback(responses.GET, dj_settings.OPEN_METEO_BASE_URL, callback=meteo_callback())
    c = APIClient()
    for _ in range(4):
        c.post(URL, payload(), format="json")
    with CaptureQueriesContext(connection) as ctx:
        data = c.get("/api/analyses/").json()
    assert len(data) == 4 and all(d["route_count"] == 2 for d in data)
    assert len(ctx) == 1


@pytest.mark.django_db
@responses.activate
def test_detail_endpoint_query_count_independent_of_checkpoints():
    mock_routing([ga_route(0.0), ga_route(0.6), ga_route(1.2)])
    responses.add_callback(responses.GET, dj_settings.OPEN_METEO_BASE_URL, callback=meteo_callback())
    c = APIClient()
    aid = c.post(URL, payload(checkpoint_interval_miles=10), format="json").json()["id"]
    with CaptureQueriesContext(connection) as ctx:
        c.get(f"/api/analyses/{aid}/")
    assert len(ctx) <= 5  # analysis + routes + checkpoints + weather (+ none per row)


@pytest.mark.django_db
@responses.activate
def test_providers_are_swappable_via_settings(settings):
    """A different routing provider module can be plugged in without touching the pipeline."""
    from apps.routing.services.routing_service import RouteCandidate, RouteSearchResult
    from apps.routing.services.geometry import cumulative_miles

    fake = types.ModuleType("fake_routing_provider")
    coords = [(-100 + i * 0.05, 40.0) for i in range(41)]
    cum = cumulative_miles(coords)

    def find(origin, destination, wanted=None, vehicle_mode=None):
        return RouteSearchResult([RouteCandidate(coords, cum[-1], 3600, [t / cum[-1] * 3600 for t in cum], "proportional_distance", "custom", cum)], [])

    fake.find_routes = find
    sys.modules["fake_routing_provider"] = fake
    settings.ROUTING_PROVIDER = "fake_routing_provider"
    responses.add_callback(responses.GET, dj_settings.OPEN_METEO_BASE_URL, callback=meteo_callback())
    res = APIClient().post(URL, payload(), format="json")
    assert res.status_code == 201 and res.json()["routes"][0]["provider_profile"] == "custom"
    assert not any("/v1/routing" in c.request.url for c in responses.calls)  # Geoapify routing never contacted


@responses.activate
def test_many_weather_batches_run_concurrently_and_stay_correct(settings):
    import json
    from apps.weather.services.weather_service import fetch_series
    settings.WEATHER_MAX_WORKERS = 4
    pts = [(25.0 + i * 0.05, -90.0 + i * 0.03) for i in range(260)]  # 6 batches
    def cb(req):
        n = len(req.params["latitude"].split(","))
        return 200, {}, json.dumps([{"hourly": {"time": [0, 3600], "wind_speed_10m": [1, 2], "rain": [0, 0], "snowfall": [0, 0]}}] * n)
    responses.add_callback(responses.GET, dj_settings.OPEN_METEO_BASE_URL, callback=cb)
    res = fetch_series(pts)
    assert len(responses.calls) == 6 and len(res.series) == len(set(res.series)) and not res.failed_keys
    assert all(s is not None for s in res.series.values())


@responses.activate
def test_one_failed_weather_batch_degrades_only_its_locations(settings):
    import json
    from apps.weather.services.weather_service import fetch_series
    pts = [(25.0 + i * 0.05, -90.0 + i * 0.03) for i in range(120)]  # batches of 50,50,20
    ok = lambda n: json.dumps([{"hourly": {"time": [0], "wind_speed_10m": [1], "rain": [0], "snowfall": [0]}}] * n)
    def cb(req):
        lats = req.params["latitude"].split(",")
        return (500, {}, "") if float(lats[0]) == 25.0 else (200, {}, ok(len(lats)))
    responses.add_callback(responses.GET, dj_settings.OPEN_METEO_BASE_URL, callback=cb)
    res = fetch_series(pts)
    assert len(res.failed_keys) == 50 and sum(s is not None for s in res.series.values()) == 70


@pytest.mark.django_db
def test_geocode_endpoint_has_its_own_throttle_scope():
    from apps.routing.views import GeocodeView
    assert GeocodeView.throttle_scope == "geocode"
    assert "geocode" in dj_settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
