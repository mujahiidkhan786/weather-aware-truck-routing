import pytest

from apps.risk_engine.constants import RiskLevel as R
from apps.risk_engine.services.route_metrics import MetricCheckpoint as C
from apps.risk_engine.services.route_metrics import compute_route_metrics, owned_intervals


def test_intervals_tile_the_route():
    iv = owned_intervals([0, 10, 20, 25], 25)
    assert iv == [(0, 5), (5, 15), (15, 22.5), (22.5, 25)]
    assert sum(e - s for s, e in iv) == pytest.approx(25)


def test_risk_miles_sum_to_total_and_split_by_level():
    m = compute_route_metrics([C(0, R.LOW), C(10, R.SEVERE), C(20, R.HIGH), C(25, R.NO_TRAVEL)], 25)
    assert m.low_miles == pytest.approx(5)
    assert m.severe_miles == pytest.approx(10)
    assert m.high_miles == pytest.approx(7.5)
    assert m.no_travel_miles == pytest.approx(2.5) and m.has_no_travel
    assert sum(m.miles_by_level.values()) == pytest.approx(25)


def test_average_is_distance_weighted_not_checkpoint_count():
    # 1 low checkpoint owning 45 mi, 1 severe checkpoint owning 5 mi -> (1*45 + 4*5)/50 = 1.3
    m = compute_route_metrics([C(0, R.LOW), C(50, R.SEVERE)], 50)
    assert m.average_risk == pytest.approx(2.5)  # midpoint split 25/25
    m2 = compute_route_metrics([C(0, R.LOW), C(40, R.LOW), C(50, R.SEVERE)], 50)
    assert m2.average_risk == pytest.approx((1 * 45 + 4 * 5) / 50)


def test_no_travel_is_distinct_from_severe():
    m = compute_route_metrics([C(0, R.NO_TRAVEL), C(10, R.NO_TRAVEL)], 10)
    assert m.severe_miles == 0 and m.no_travel_miles == pytest.approx(10) and m.average_risk == 5


def test_unknown_miles_excluded_from_average():
    m = compute_route_metrics([C(0, R.LOW), C(10, None), C(20, R.HIGH)], 20)
    assert m.unknown_miles == pytest.approx(10)
    assert m.average_risk == pytest.approx((1 * 5 + 3 * 5) / 10)


def test_all_unknown():
    m = compute_route_metrics([C(0, None), C(10, None)], 10)
    assert m.average_risk is None and m.unknown_miles == pytest.approx(10)
