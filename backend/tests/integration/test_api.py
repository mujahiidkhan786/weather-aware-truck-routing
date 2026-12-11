"""End-to-end API tests with Geoapify and Open-Meteo mocked at the HTTP boundary."""
import json
import re
from datetime import timedelta

import pytest
import responses
from django.conf import settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.analysis.models import RouteAnalysis
from tests.helpers import GEOCODE_URL, ROUTING_URL, ga_route, geocode_json, mock_routing

pytestmark = pytest.mark.django_db
URL = "/api/routes/analyze/"


def meteo_callback(wind_fn=lambda lat, lon: 10.0, rain_fn=lambda lat, lon: 0.0, hours=24 * 17):
    def cb(request):
        lats = [float(x) for x in request.params["latitude"].split(",")]
        lons = [float(x) for x in request.params["longitude"].split(",")]
        start = int((timezone.now() - timedelta(days=1)).replace(minute=0, second=0, microsecond=0).timestamp())
        n = hours
        out = [{"hourly": {"time": [start + 3600 * i for i in range(n)],
                           "wind_speed_10m": [wind_fn(la, lo)] * n, "rain": [rain_fn(la, lo)] * n, "snowfall": [0.0] * n}}
               for la, lo in zip(lats, lons)]
        return 200, {}, json.dumps(out)
    return cb


def payload(**over):
    body = {
        "origin": {"label": "A", "latitude": 40.0, "longitude": -100.0},
        "destination": {"label": "B", "latitude": 40.0, "longitude": -98.0},
        "departure_time": (timezone.now() + timedelta(hours=3)).isoformat(),
        "load_weight_lbs": 42000, "checkpoint_interval_miles": 25,
    }
    body.update(over)
    return body


def mock_services(routes, **meteo):
    mock_routing(routes)
    responses.add_callback(responses.GET, settings.OPEN_METEO_BASE_URL, callback=meteo_callback(**meteo))


@responses.activate
def test_analyze_returns_three_routes_with_checkpoints_and_recommendation():
    mock_services([ga_route(0.0), ga_route(0.6), ga_route(1.2)])
    res = APIClient().post(URL, payload(), format="json")
    assert res.status_code == 201, res.content
    data = res.json()
    assert len(data["routes"]) == 3
    assert data["recommendation"]["recommended_route_id"] in [r["id"] for r in data["routes"]]
    assert sum(r["is_recommended"] for r in data["routes"]) == 1
    for r in data["routes"]:
        cps = r["checkpoints"]
        assert cps[0]["is_origin"] and cps[-1]["is_destination"]
        assert cps[0]["distance_miles"] == 0 and cps[-1]["distance_miles"] == pytest.approx(r["distance_miles"])
        assert all(c["eta"] and c["weather"]["available"] for c in cps)
        assert sum(r["risk_miles"].values()) == pytest.approx(r["distance_miles"], abs=0.1)
        assert r["geometry"] and r["arrival_time"]
    assert any("'truck' routing mode" in w and "not sent to the router" in w for w in data["warnings"])
    assert data["vehicle_mode"] == "truck"


@responses.activate
def test_weather_is_fetched_per_checkpoint_eta_and_batched():
    mock_services([ga_route(0.0)])
    APIClient().post(URL, payload(), format="json")
    om_calls = [c for c in responses.calls if c.request.url.startswith(settings.OPEN_METEO_BASE_URL)]
    assert len(om_calls) == 1  # all checkpoints batched into one request


@responses.activate
def test_high_wind_with_heavy_load_flags_no_travel_and_load_rule():
    mock_services([ga_route(0.0), ga_route(0.6)], wind_fn=lambda la, lo: 50.0)
    res = APIClient().post(URL, payload(load_weight_lbs=30_001), format="json").json()
    route = res["routes"][0]
    assert route["has_no_travel"] and route["risk_miles"]["no_travel"] > 0
    assert route["checkpoints"][0]["overall_risk"] == "no_travel" and "30,000" in route["checkpoints"][0]["load_rule"]
    assert any("No Travel" in w for w in res["recommendation"]["warnings"])
    light = APIClient().post(URL, payload(load_weight_lbs=30_000), format="json").json()
    assert light["routes"][0]["risk_miles"]["no_travel"] == 0 and light["routes"][0]["risk_miles"]["severe"] > 0


@responses.activate
def test_route_avoiding_bad_weather_is_recommended_even_if_slower():
    # Route 1 (fast, lat ~40) has heavy rain; route 2 (lat ~41 apex) is clear but slower.
    mock_services([ga_route(0.0, 60), ga_route(1.0, 90)], rain_fn=lambda la, lo: 0.7 if la < 40.2 else 0.0)
    res = APIClient().post(URL, payload(), format="json").json()
    by_name = {r["name"]: r for r in res["routes"]}
    assert by_name["Route 1"]["risk_miles"]["severe"] > by_name["Route 2"]["risk_miles"]["severe"]
    assert res["recommendation"]["recommended_route_id"] == by_name["Route 2"]["id"]
    assert "Severe miles" in res["recommendation"]["reason"]


@responses.activate
def test_fewer_than_three_routes_is_explained_not_faked():
    mock_services([ga_route(0.0)])
    res = APIClient().post(URL, payload(), format="json").json()
    assert len(res["routes"]) == 1
    assert any("only 1 distinct route" in w for w in res["warnings"])


@responses.activate
def test_weather_api_failure_returns_503_with_safe_message():
    mock_routing([ga_route(0.0)])
    responses.add(responses.GET, settings.OPEN_METEO_BASE_URL, status=500)
    res = APIClient().post(URL, payload(), format="json")
    assert res.status_code == 502 and res.json()["error"]["code"] == "upstream_error"
    assert RouteAnalysis.objects.count() == 0


@responses.activate
def test_routing_provider_failure_returns_502():
    responses.add(responses.GET, ROUTING_URL, status=500)
    res = APIClient().post(URL, payload(), format="json")
    assert res.status_code == 502


@responses.activate
def test_checkpoints_past_forecast_horizon_are_unknown_not_low():
    # Forecast covers only the first 26 hours (1 past day + 2h); trip departs in 3h and lasts 40 min.
    mock_routing([ga_route(0.0, 300.0)])
    responses.add_callback(responses.GET, settings.OPEN_METEO_BASE_URL, callback=meteo_callback(hours=26))
    res = APIClient().post(URL, payload(departure_time=(timezone.now() + timedelta(hours=3)).isoformat()), format="json").json()
    route = res["routes"][0]
    assert route["risk_miles"]["unknown"] > 0
    unavailable = [c for c in route["checkpoints"] if not c["weather"]["available"]]
    assert unavailable and all(c["overall_risk"] is None for c in unavailable)
    assert any("forecast horizon" in w for w in res["warnings"])


@pytest.mark.parametrize("override,field", [
    ({"load_weight_lbs": 0}, "load_weight_lbs"),
    ({"load_weight_lbs": -5}, "load_weight_lbs"),
    ({"checkpoint_interval_miles": 15}, "checkpoint_interval_miles"),
    ({"departure_time": "not-a-date"}, "departure_time"),
    ({"departure_time": "2026-01-15T08:00:00"}, "departure_time"),
    ({"departure_time": "2001-01-01T08:00:00Z"}, "departure_time"),
    ({"origin": {"label": "A", "latitude": 40.0}}, "origin"),
    ({"origin": {"label": "B", "latitude": 40.0, "longitude": -98.0}}, "destination"),
    ({"destination": {"label": " a "}}, "destination"),
])
def test_validation_errors(override, field):
    res = APIClient().post(URL, payload(**override), format="json")
    assert res.status_code == 400
    body = res.json()["error"]
    assert body["code"] == "validation_error" and field in body["details"]


def test_missing_fields():
    res = APIClient().post(URL, {}, format="json")
    assert res.status_code == 400 and {"origin", "destination", "departure_time", "load_weight_lbs"} <= set(res.json()["error"]["details"])


@responses.activate
def test_interval_defaults_to_setting():
    mock_services([ga_route(0.0)])
    body = payload()
    del body["checkpoint_interval_miles"]
    res = APIClient().post(URL, body, format="json").json()
    assert res["checkpoint_interval_miles"] == settings.DEFAULT_CHECKPOINT_INTERVAL


@responses.activate
@pytest.mark.parametrize("interval", [10, 25, 50])
def test_all_intervals(interval):
    mock_services([ga_route(0.0)])
    res = APIClient().post(URL, payload(checkpoint_interval_miles=interval), format="json").json()
    cps = res["routes"][0]["checkpoints"]
    gaps = [b["distance_miles"] - a["distance_miles"] for a, b in zip(cps, cps[1:])]
    assert all(g == pytest.approx(interval, abs=0.01) for g in gaps[:-1]) and gaps[-1] <= interval + 0.01


@responses.activate
def test_detail_checkpoints_forecast_and_history_endpoints():
    mock_services([ga_route(0.0), ga_route(0.6)], wind_fn=lambda la, lo: 20.0 + lo + 100)
    c = APIClient()
    analysis = c.post(URL, payload(), format="json").json()
    rid = analysis["routes"][0]["id"]
    detail = c.get(f"/api/routes/{rid}/").json()
    assert detail["id"] == rid and detail["geometry"] and "checkpoints" not in detail
    cps = c.get(f"/api/routes/{rid}/checkpoints/").json()
    assert len(cps) == len(analysis["routes"][0]["checkpoints"]) and "weather" in cps[0]
    fc = c.get(f"/api/routes/{rid}/forecast/").json()
    assert fc["hours"] == 48 and len(fc["times"]) == 49 and fc["units"]["wind"] == "mph"
    pts = fc["points"]
    assert {p["kind"] for p in pts} == {"checkpoint", "corridor"}
    assert all(len(p["wind_mph"]) == 49 for p in pts) and fc["available_hours"][0] is True
    assert c.get(f"/api/analyses/{analysis['id']}/").status_code == 200
    assert len(c.get("/api/analyses/").json()) == 1
    assert c.get("/api/routes/00000000-0000-0000-0000-000000000000/").status_code == 404


@responses.activate
def test_geocode_endpoint_and_validation():
    responses.add(responses.GET, GEOCODE_URL, json=geocode_json("Dallas, TX", 32.8, -96.8))
    c = APIClient()
    assert c.get("/api/geocode/", {"q": "dal"}).json()[0]["label"] == "Dallas, TX"
    assert c.get("/api/geocode/", {"q": "d"}).status_code == 400


@responses.activate
def test_origin_free_text_is_geocoded():
    responses.add(responses.GET, GEOCODE_URL, json=geocode_json("Place", 40.0, -100.0))
    mock_services([ga_route(0.0)])
    body = payload(origin={"label": "Some free text"})
    res = APIClient().post(URL, body, format="json")
    assert res.status_code == 201 and res.json()["origin"]["label"] == "Place"


@responses.activate
@pytest.mark.parametrize("mode", ["heavy_truck", "drive"])
def test_vehicle_mode_is_forwarded_stored_and_disclosed(mode):
    calls = []
    mock_routing([ga_route(0.0)], calls)
    responses.add_callback(responses.GET, settings.OPEN_METEO_BASE_URL, callback=meteo_callback())
    res = APIClient().post(URL, payload(vehicle_mode=mode), format="json").json()
    assert res["vehicle_mode"] == mode and all(c["mode"] == mode for c in calls)
    assert any(mode in w or "passenger-car" in w for w in res["warnings"])
    assert RouteAnalysis.objects.get(pk=res["id"]).vehicle_mode == mode


def test_invalid_vehicle_mode_rejected():
    res = APIClient().post(URL, payload(vehicle_mode="spaceship"), format="json")
    assert res.status_code == 400 and "vehicle_mode" in res.json()["error"]["details"]


@responses.activate
def test_stops_are_off_by_default_and_leave_etas_unchanged():
    mock_services([ga_route(0.0)])
    res = APIClient().post(URL, payload(), format="json").json()
    r = res["routes"][0]
    assert res["include_stops"] is False and r["stops"] == [] and r["stop_minutes"] == 0


@responses.activate
def test_include_stops_delays_etas_and_arrival_and_stores_stops(settings):
    settings.FUEL_STOP_INTERVAL_MILES = 0
    settings.HOS_BREAK_AFTER_HOURS = 0.5  # trigger within the short mocked route (40 segments x 60 s = 40 min)
    settings.HOS_BREAK_MINUTES = 30
    settings.ANALYSIS_REUSE_SECONDS = 0
    mock_services([ga_route(0.0)])
    base = APIClient().post(URL, payload(), format="json").json()["routes"][0]
    with_stops = APIClient().post(URL, payload(include_stops=True), format="json").json()
    r = with_stops["routes"][0]
    assert with_stops["include_stops"] is True and len(r["stops"]) == 1
    stop = r["stops"][0]
    assert stop["kind"] == "break" and stop["duration_minutes"] == 30
    assert r["stop_minutes"] == 30 and r["duration_minutes"] == pytest.approx(base["duration_minutes"] + 30, abs=0.2)
    # checkpoints after the stop are exactly 30 minutes later; those before are unchanged
    from datetime import datetime
    delta = lambda a, b: (datetime.fromisoformat(a["eta"]) - datetime.fromisoformat(b["eta"])).total_seconds()
    shifts = {round(delta(a, b)) for a, b in zip(r["checkpoints"], base["checkpoints"])}
    assert shifts == {0, 1800}
    assert any("hours-of-service" in w for w in with_stops["warnings"])
    assert RouteAnalysis.objects.get(pk=with_stops["id"]).include_stops is True


@responses.activate
def test_stops_flag_is_part_of_reuse_identity():
    mock_services([ga_route(0.0)])
    body = payload()
    first = APIClient().post(URL, body, format="json")
    again = APIClient().post(URL, body, format="json")
    other = APIClient().post(URL, {**body, "include_stops": True}, format="json")
    assert (first.status_code, again.status_code, other.status_code) == (201, 200, 201)
