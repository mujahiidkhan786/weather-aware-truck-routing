import pytest
import responses
from django.conf import settings

from apps.routing.services import geocoding_service
from apps.routing.services.routing_service import find_routes, route_variants
from core.exceptions import ConfigurationError, GeocodingError, RoutingError, UpstreamError
from tests.helpers import GEOCODE_URL, ROUTING_URL, ga_route, geocode_json, mock_routing

O, D = (-100, 40), (-98, 40)


@responses.activate
def test_three_distinct_routes_returned_fastest_first_with_one_request_per_variant():
    calls = []
    mock_routing([ga_route(0.0, 60), ga_route(0.8, 70), ga_route(1.6, 80)], calls)
    result = find_routes(O, D)
    assert len(result.routes) == 3 and not result.notes
    assert len(calls) == 3  # Geoapify gives one route per request
    assert sorted(c["type"] for c in calls) == sorted(["balanced", "short", "less_maneuvers"])  # parallel: order not guaranteed
    assert [r.duration_seconds for r in result.routes] == sorted(r.duration_seconds for r in result.routes)
    assert all(r.eta_method == "segment_annotations" for r in result.routes)
    assert len(result.routes[0].cumulative_seconds) == len(result.routes[0].coordinates)
    assert {r.profile for r in result.routes} == {"truck/balanced", "truck/short", "truck/less_maneuvers"}


@responses.activate
def test_request_parameters_waypoints_mode_and_key():
    calls = []
    mock_routing([ga_route(0.0)], calls)
    find_routes(O, D, vehicle_mode="heavy_truck")
    q = responses.calls[0].request.params
    assert q["waypoints"] == "lonlat:-100.00000,40.00000|lonlat:-98.00000,40.00000"
    assert q["mode"] == "heavy_truck" and q["format"] == "geojson" and q["apiKey"] == "test-key"


@responses.activate
def test_default_mode_comes_from_settings(settings):
    settings.GEOAPIFY_ROUTING_MODE = "medium_truck"
    mock_routing([ga_route(0.0)])
    find_routes(O, D)
    assert responses.calls[0].request.params["mode"] == "medium_truck"


@responses.activate
def test_duplicates_dropped_and_extra_variants_tried_then_shortfall_explained():
    calls = []
    mock_routing([ga_route(0.0), ga_route(0.8)], calls)  # only 2 genuinely different roads exist
    result = find_routes(O, D)
    assert len(result.routes) == 2
    assert len(calls) == len(route_variants())  # all variants tried before giving up
    assert any("only 2 distinct" in n and "5 route variants" in n for n in result.notes)
    assert any(c.get("avoid") == "highways" for c in calls)


@responses.activate
def test_extra_avoid_variants_fill_the_third_route():
    calls = []
    # variants: balanced, short, less_maneuvers, avoid-highways, avoid-tolls
    mock_routing([ga_route(0.0), ga_route(0.0), ga_route(0.0), ga_route(1.2)], calls)
    result = find_routes(O, D)
    assert len(result.routes) == 2 and len(calls) == 5 and any("avoid-highways" in r.profile for r in result.routes)


@responses.activate
def test_single_route_only():
    mock_routing([ga_route(0.0)])
    result = find_routes(O, D)
    assert len(result.routes) == 1 and any("only 1 distinct route " in n for n in result.notes)


@responses.activate
def test_step_durations_drive_cumulative_time_not_constant_speed():
    feature = ga_route(0.0, 60, n=20, step_len=10)
    feature["properties"]["legs"][0]["steps"][0]["time"] = 100.0   # first half fast
    feature["properties"]["legs"][0]["steps"][1]["time"] = 1000.0  # second half slow
    feature["properties"]["time"] = 1100.0
    mock_routing([feature])
    r = find_routes(O, D).routes[0]
    assert r.cumulative_seconds[10] == pytest.approx(100) and r.cumulative_seconds[-1] == pytest.approx(1100)
    assert r.cumulative_seconds[5] == pytest.approx(50, rel=0.05)  # time split by distance inside a step
    assert r.eta_method == "segment_annotations"


@responses.activate
def test_multi_leg_geometry_is_joined_without_duplicate_vertex():
    one = ga_route(0.0, 60, n=20)
    coords = one["geometry"]["coordinates"][0]
    leg1, leg2 = coords[:11], coords[10:]
    one["geometry"]["coordinates"] = [leg1, leg2]
    one["properties"]["legs"] = [
        {"steps": [{"from_index": 0, "to_index": 10, "time": 600}]},
        {"steps": [{"from_index": 0, "to_index": 10, "time": 600}]},
    ]
    one["properties"]["time"] = 1200
    mock_routing([one])
    r = find_routes(O, D).routes[0]
    assert len(r.coordinates) == 21 and r.cumulative_seconds[-1] == pytest.approx(1200) and r.eta_method == "segment_annotations"


@responses.activate
def test_proportional_fallback_when_steps_missing():
    mock_routing([ga_route(steps=False)])
    r = find_routes(O, D).routes[0]
    assert r.eta_method == "proportional_distance" and r.cumulative_seconds[-1] == pytest.approx(r.duration_seconds)


@responses.activate
def test_proportional_fallback_when_steps_are_inconsistent():
    feature = ga_route(0.0)
    feature["properties"]["legs"][0]["steps"] = feature["properties"]["legs"][0]["steps"][:3]  # gaps in coverage
    mock_routing([feature])
    assert find_routes(O, D).routes[0].eta_method == "proportional_distance"


@responses.activate
def test_provider_says_no_route():
    responses.add(responses.GET, ROUTING_URL, status=400)
    with pytest.raises(RoutingError):
        find_routes(O, D)


@responses.activate
def test_empty_feature_list_is_no_route():
    responses.add(responses.GET, ROUTING_URL, json={"type": "FeatureCollection", "features": []})
    with pytest.raises(RoutingError):
        find_routes(O, D)


@responses.activate
def test_upstream_failure_surfaces_safely_without_leaking_the_key():
    responses.add(responses.GET, ROUTING_URL, status=500)
    with pytest.raises(UpstreamError) as e:
        find_routes(O, D)
    assert "test-key" not in e.value.message


@responses.activate
def test_rejected_key_is_reported_as_configuration_problem():
    responses.add(responses.GET, ROUTING_URL, status=401)
    with pytest.raises(ConfigurationError) as e:
        find_routes(O, D)
    assert "test-key" not in e.value.message and "GEOAPIFY_API_KEY" in e.value.message


@responses.activate
def test_one_failing_variant_does_not_discard_the_others():
    ok = ga_route(0.0)
    def cb(request):
        import json
        if request.params["type"] == "short":
            return 500, {}, ""
        return 200, {}, json.dumps({"type": "FeatureCollection", "features": [ok]})
    responses.add_callback(responses.GET, ROUTING_URL, callback=cb)
    result = find_routes(O, D)
    assert len(result.routes) == 1 and any("failed" in n for n in result.notes)


def test_missing_key(settings):
    settings.GEOAPIFY_API_KEY = ""
    with pytest.raises(ConfigurationError):
        find_routes(O, D)
    with pytest.raises(ConfigurationError):
        geocoding_service.search_locations("Dallas")


@responses.activate
def test_geocode_parses_json_results_and_sends_country_filter():
    responses.add(responses.GET, GEOCODE_URL, json={"results": [
        {"formatted": "Dallas, TX, United States of America", "lat": 32.78, "lon": -96.8},
        {"address_line1": "Denton", "address_line2": "TX, USA", "lat": 33.0, "lon": -97.0},
    ]})
    res = geocoding_service.search_locations("dal")
    assert res[0].label.startswith("Dallas") and res[0].latitude == 32.78 and res[0].longitude == -96.8
    assert res[1].label == "Denton, TX, USA"
    q = responses.calls[0].request.params
    assert q["filter"] == f"countrycode:{settings.GEOCODING_COUNTRY}" and q["text"] == "dal" and q["apiKey"] == "test-key"


@responses.activate
def test_geocode_accepts_geojson_features_too():
    responses.add(responses.GET, GEOCODE_URL, json={"features": [{"properties": {"formatted": "X", "lat": 1.0, "lon": 2.0}}]})
    assert geocoding_service.search_locations("xx")[0].longitude == 2.0


@responses.activate
def test_geocode_not_found():
    responses.add(responses.GET, GEOCODE_URL, json={"results": []})
    with pytest.raises(GeocodingError):
        geocoding_service.geocode("zzzzzz")


@responses.activate
def test_geocode_bad_key():
    responses.add(responses.GET, GEOCODE_URL, status=401)
    with pytest.raises(ConfigurationError):
        geocoding_service.search_locations("dallas")
