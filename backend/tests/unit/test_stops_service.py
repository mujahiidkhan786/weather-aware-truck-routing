"""Rest-break / fuel-stop planner: simplified US property-carrying HOS simulation."""
import pytest

from apps.routing.services.stops_service import StopRules, elapsed_with_stops, plan_stops, total_stop_seconds

H = 3600.0
RULES = StopRules(break_after=8 * H, break_seconds=1800, driving_limit=11 * H, window=14 * H, off_duty=10 * H,
                  fuel_miles=0, fuel_seconds=1200)


def line(miles, mph=60.0, step=1.0):
    """Straight east-west line, one vertex per `step` miles, constant speed."""
    n = int(miles / step)
    cum_miles = [i * step for i in range(n + 1)]
    return [[-100 + m * 0.013, 40.0] for m in cum_miles], cum_miles, [m / mph * H for m in cum_miles]


def plan(miles, rules=RULES, mph=60.0):
    return plan_stops(*line(miles, mph), rules)


def test_short_trip_needs_no_stops():
    assert plan(400) == []  # 6.7 h of driving


def test_break_after_eight_hours_of_driving():
    stops = plan(600)  # 10 h of driving
    assert [s.kind for s in stops] == ["break"]
    assert stops[0].driving_seconds == pytest.approx(8 * H)
    assert stops[0].distance_miles == pytest.approx(480, abs=1)
    assert stops[0].duration_seconds == 1800


def test_ten_hour_rest_at_eleven_hours_driving():
    kinds = [(s.kind, round(s.driving_seconds / H, 2)) for s in plan(800)]  # 13.3 h of driving
    assert kinds == [("break", 8.0), ("rest", 11.0)]


def test_break_counter_resets_after_rest():
    # 16 h of driving: break@8, rest@11, then 5 h driven -> no second break needed before the end.
    assert [s.kind for s in plan(960)] == ["break", "rest"]
    # 25 h: break, rest, break (8 h after the rest ends at 19 h), rest at 22 h.
    assert [s.kind for s in plan(1500)] == ["break", "rest", "break", "rest"]


def test_window_limit_triggers_rest_before_driving_limit():
    # Frequent fuel stops eat the 14 h on-duty window before 11 h of driving accrues.
    rules = StopRules(8 * H, 1800, 11 * H, 14 * H, 10 * H, fuel_miles=100, fuel_seconds=3600)
    stops = plan(900, rules)
    rest = next(s for s in stops if s.kind == "rest")
    assert "14-hour" in rest.reason and rest.driving_seconds < 11 * H


def test_fuel_stops_every_interval_but_not_near_destination():
    rules = StopRules(99 * H, 0, 99 * H, 99 * H, 0, fuel_miles=100, fuel_seconds=900)
    stops = plan(350, rules)
    assert [round(s.distance_miles) for s in stops] == [100, 200, 300]
    assert all(s.kind == "fuel" and s.duration_seconds == 900 for s in stops)
    assert plan(303, rules)[-1].distance_miles == pytest.approx(200, abs=1)  # 300 is within 5 mi of the end


def test_delay_before_accumulates_and_elapsed_adds_completed_stops():
    stops = plan(800)  # break (30 min) then rest (10 h)
    assert [s.delay_before_seconds for s in stops] == [0, 1800]
    assert elapsed_with_stops(7 * H, stops) == 7 * H            # before any stop
    assert elapsed_with_stops(8 * H, stops) == 8 * H            # arriving AT the break
    assert elapsed_with_stops(9 * H, stops) == 9 * H + 1800     # after the break
    assert elapsed_with_stops(13 * H, stops) == 13 * H + 1800 + 10 * H
    assert total_stop_seconds(stops) == 1800 + 10 * H


def test_stop_positions_lie_on_the_route():
    coords, cm, cs = line(800)
    for s in plan_stops(coords, cm, cs, RULES):
        assert -100 <= s.longitude <= coords[-1][0] and s.latitude == pytest.approx(40.0)


def test_slow_segments_shift_stop_location_by_time_not_distance():
    # first 200 mi at 25 mph (8 h) then 60 mph: the 8-h break must fall at mile 200, not 480.
    coords, cm, _ = line(700)
    cs = [m / 25 * H if m <= 200 else 8 * H + (m - 200) / 60 * H for m in cm]
    stop = plan_stops(coords, cm, cs, RULES)[0]
    assert stop.kind == "break" and stop.distance_miles == pytest.approx(200, abs=1)


def test_defaults_come_from_settings(settings):
    settings.FUEL_STOP_INTERVAL_MILES = 0
    rules = StopRules.from_settings()
    assert rules.break_after == 8 * H and rules.driving_limit == 11 * H and rules.fuel_miles == 0
