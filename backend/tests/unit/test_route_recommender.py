import pytest

from apps.risk_engine.constants import RiskLevel as R
from apps.risk_engine.services.route_metrics import RouteMetrics
from apps.risk_engine.services.route_recommender import RouteSummary, recommend_routes


def route(rid, severe=0, high=0, avg=1.0, minutes=100, no_travel=0, unknown=0):
    m = RouteMetrics(100, {R.SEVERE: severe, R.HIGH: high, R.NO_TRAVEL: no_travel}, unknown, avg)
    return RouteSummary(rid, f"Route {rid}", m, minutes)


def test_fewest_severe_miles_wins_over_everything():
    rec = recommend_routes([route("a", severe=5, high=0, avg=1.0, minutes=60), route("b", severe=1, high=80, avg=3.5, minutes=300)])
    assert rec.recommended_route_id == "b"
    assert "Severe miles" in rec.reason


def test_high_miles_breaks_severe_tie():
    rec = recommend_routes([route("a", high=30), route("b", high=10, minutes=500)])
    assert rec.recommended_route_id == "b" and "High-risk miles" in rec.reason and "tied on Severe miles" in rec.reason


def test_average_risk_breaks_next_tie():
    rec = recommend_routes([route("a", avg=1.6), route("b", avg=1.4, minutes=400)])
    assert rec.recommended_route_id == "b"


def test_travel_time_is_last_resort():
    rec = recommend_routes([route("a", minutes=120), route("b", minutes=90), route("c", minutes=100)])
    assert [r["route_id"] for r in rec.ranking] == ["b", "c", "a"]
    assert rec.recommended_route_id == "b"


def test_ranking_contains_all_routes_and_comparisons():
    rec = recommend_routes([route("a"), route("b", minutes=90), route("c", minutes=95)])
    assert [r["rank"] for r in rec.ranking] == [1, 2, 3]
    assert len(rec.risk_comparison) == 3 and len(rec.time_comparison) == 3
    assert rec.time_comparison[0]["minutes_vs_fastest"] == 10


def test_no_travel_flagged_but_not_reranked_by_default():
    rec = recommend_routes([route("a", no_travel=20), route("b", severe=1)])
    assert rec.recommended_route_id == "a"  # spec order: severe miles first
    assert any("No Travel" in w and "does not" in w for w in rec.warnings)


def test_no_travel_first_policy():
    rec = recommend_routes([route("a", no_travel=20), route("b", severe=1)], "no_travel_first")
    assert rec.recommended_route_id == "b"


def test_no_travel_as_severe_policy():
    rec = recommend_routes([route("a", no_travel=20), route("b", severe=5)], "no_travel_as_severe")
    assert rec.recommended_route_id == "b"


def test_unknown_policy_rejected():
    with pytest.raises(ValueError):
        recommend_routes([route("a")], "bogus")


def test_unknown_weather_sorts_last_on_average():
    rec = recommend_routes([route("a", avg=None), route("b", avg=2.0)])
    assert rec.recommended_route_id == "b"


def test_single_route():
    rec = recommend_routes([route("only")])
    assert rec.recommended_route_id == "only" and "only route" in rec.reason
