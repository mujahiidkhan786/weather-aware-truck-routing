"""Test doubles for Geoapify (HTTP level, via `responses`)."""
import json

import responses

from apps.routing.services.routing_service import route_variants

ROUTING_URL = "https://api.geoapify.com/v1/routing"
GEOCODE_URL = "https://api.geoapify.com/v1/geocode/autocomplete"


def ga_route(lat_offset=0.0, seconds_per_seg=60.0, n=40, steps=True, step_len=5):
    """A Geoapify GeoJSON route feature: one leg, MultiLineString, steps with from_index/to_index/time."""
    coords = [[-100 + i * 0.05, 40 + lat_offset * (1 - abs(2 * i / n - 1))] for i in range(n + 1)]
    step_list = []
    if steps:
        for a in range(0, n, step_len):
            b = min(a + step_len, n)
            step_list.append({"from_index": a, "to_index": b, "time": seconds_per_seg * (b - a), "distance": 1000})
    return {
        "type": "Feature",
        "properties": {"mode": "truck", "time": seconds_per_seg * n, "distance": 1, "legs": [{"steps": step_list}]},
        "geometry": {"type": "MultiLineString", "coordinates": [coords]},
    }


def variant_index(params) -> int:
    for i, v in enumerate(route_variants()):
        if params.get("type") == v["type"] and params.get("avoid") == v.get("avoid"):
            return i
    raise AssertionError(f"unexpected routing variant {dict(params)}")


def mock_routing(routes, calls=None):
    """Emulate Geoapify: ONE route per request, chosen by variant. When fewer distinct routes than variants exist,
    later variants return the last route again (a real router returns the same road), exercising de-duplication."""
    def cb(request):
        if calls is not None:
            calls.append(dict(request.params))
        route = routes[min(variant_index(request.params), len(routes) - 1)]
        return 200, {}, json.dumps({"type": "FeatureCollection", "features": [route]})
    responses.add_callback(responses.GET, ROUTING_URL, callback=cb)


def geocode_json(label, lat, lon):
    return {"results": [{"formatted": label, "lat": lat, "lon": lon}]}
