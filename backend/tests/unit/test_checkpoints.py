from datetime import datetime, timedelta, timezone

import pytest

from apps.routing.services.checkpoint_service import generate_checkpoints
from apps.routing.services.geometry import cumulative_miles, haversine_miles, interpolate_along


def line(total_degrees=4.0, step=0.05):
    """Straight line along the equator, ~69.09 mi per degree."""
    n = int(total_degrees / step)
    return [(i * step, 0.0) for i in range(n + 1)]


def timing(coords, cum_miles, mph=60.0):
    return [m / mph * 3600 for m in cum_miles]


def build(interval, degrees=4.0):
    coords = line(degrees)
    cum = cumulative_miles(coords)
    return coords, cum, generate_checkpoints(coords, cum, timing(coords, cum), interval)


def test_haversine_one_degree_equator():
    assert haversine_miles((0, 0), (1, 0)) == pytest.approx(69.09, abs=0.1)


@pytest.mark.parametrize("interval", [10, 25, 50])
def test_origin_and_destination_included(interval):
    coords, cum, cps = build(interval)
    assert cps[0].is_origin and cps[0].distance_miles == 0 and (cps[0].longitude, cps[0].latitude) == coords[0]
    assert cps[-1].is_destination and cps[-1].distance_miles == pytest.approx(cum[-1])
    assert cps[-1].longitude == pytest.approx(coords[-1][0])
    assert sum(c.is_destination for c in cps) == 1 and sum(c.is_origin for c in cps) == 1


@pytest.mark.parametrize("interval", [10, 25, 50])
def test_regular_spacing_and_final_partial_interval(interval):
    _, cum, cps = build(interval)  # total ~276.4 mi
    dists = [c.distance_miles for c in cps]
    regular = dists[:-1]
    assert regular == pytest.approx([i * interval for i in range(len(regular))])
    gaps = [b - a for a, b in zip(dists, dists[1:])]
    assert all(g == pytest.approx(interval) for g in gaps[:-1])
    assert 0 < gaps[-1] <= interval + 1e-6  # final partial (or full) interval


def test_checkpoint_counts():
    assert len(build(10)[2]) == 29  # 0,10,...,270 + destination (276.4)
    assert len(build(25)[2]) == 13  # 0,25,...,275 (12) + destination at 276.4
    assert len(build(50)[2]) == 7   # 0,50,...,250 + destination


def test_no_duplicate_checkpoint_when_route_is_exact_multiple():
    coords = [(0, 0), (0.5, 0)]
    cum = cumulative_miles(coords)
    interval = cum[-1] / 2  # exactly two intervals
    cps = generate_checkpoints(coords, cum, [0, 1000], interval)
    assert len(cps) == 3
    assert cps[-1].distance_miles == pytest.approx(cum[-1])


def test_route_shorter_than_interval_has_origin_and_destination_only():
    coords = [(0, 0), (0.05, 0)]
    cum = cumulative_miles(coords)
    cps = generate_checkpoints(coords, cum, [0, 300], 10)
    assert [c.is_origin for c in cps] == [True, False] and [c.is_destination for c in cps] == [False, True]


def test_checkpoint_positions_lie_on_the_route():
    coords, cum, cps = build(25)
    for c in cps:
        assert c.latitude == pytest.approx(0, abs=1e-9)
        assert haversine_miles((0, 0), (c.longitude, c.latitude)) == pytest.approx(c.distance_miles, abs=0.05)


def test_eta_follows_segment_durations_not_constant_speed():
    # Two segments of equal length: first takes 1 hour, second takes 3 hours.
    coords = [(0, 0), (1, 0), (2, 0)]
    cum = cumulative_miles(coords)
    secs = [0, 3600, 3600 + 3 * 3600]
    cps = generate_checkpoints(coords, cum, secs, 10)
    by_dist = {round(c.distance_miles): c.eta_offset_seconds for c in cps}
    assert by_dist[0] == 0
    half = cum[1]  # 69.09 mi == segment boundary; nearest 10-mile checkpoints
    first = [c for c in cps if c.distance_miles <= half]
    second = [c for c in cps if c.distance_miles > half and not c.is_destination]
    # a checkpoint at 60 mi is inside segment 1 (fast): 60/69.09 * 3600 s
    c60 = next(c for c in cps if round(c.distance_miles) == 60)
    assert c60.eta_offset_seconds == pytest.approx(60 / half * 3600, rel=1e-3)
    # a checkpoint at 100 mi is inside segment 2 (slow): 3600 + (100-69.09)/69.09 * 10800
    c100 = next(c for c in cps if round(c.distance_miles) == 100)
    assert c100.eta_offset_seconds == pytest.approx(3600 + (100 - half) / half * 10800, rel=1e-3)
    assert cps[-1].eta_offset_seconds == pytest.approx(14400)
    assert second and first


def test_eta_is_timezone_aware_departure_plus_offset():
    dep = datetime(2026, 1, 15, 8, 0, tzinfo=timezone(timedelta(hours=-5)))
    coords, cum, cps = build(50)
    eta = dep + timedelta(seconds=cps[2].eta_offset_seconds)
    assert eta.tzinfo is not None
    assert eta == dep + timedelta(hours=100 / 60)  # 100 mi at 60 mph


def test_interpolate_clamps_outside_range():
    coords = [(0, 0), (1, 0)]
    cum = cumulative_miles(coords)
    assert interpolate_along(coords, cum, -5)[0] == (0, 0)
    assert interpolate_along(coords, cum, 1e9)[0] == (1, 0)
