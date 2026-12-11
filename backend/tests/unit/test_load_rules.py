import pytest

from apps.risk_engine.constants import RiskLevel as R
from apps.risk_engine.services.load_rules import apply_load_rules
from apps.risk_engine.services.risk_calculator import assess_checkpoint


def test_50mph_30000_lbs_is_not_over_threshold():  # strict >
    r = assess_checkpoint(50, 0, 0, 30_000)
    assert r.overall_risk == R.SEVERE and r.load_rule is None


def test_50mph_30001_lbs_is_no_travel():
    r = assess_checkpoint(50, 0, 0, 30_001)
    assert r.overall_risk == R.NO_TRAVEL and "30,000" in r.load_rule
    assert r.wind_risk == R.SEVERE and r.load_adjusted_wind_risk == R.NO_TRAVEL


def test_40mph_40000_lbs_is_high():  # strict >
    r = assess_checkpoint(40, 0, 0, 40_000)
    assert r.overall_risk == R.HIGH and r.load_rule is None


def test_40mph_40001_lbs_is_severe():
    r = assess_checkpoint(40, 0, 0, 40_001)
    assert r.overall_risk == R.SEVERE and "40,000" in r.load_rule


@pytest.mark.parametrize("load", [1, 10_000, 80_000])
def test_55mph_no_travel_for_any_load(load):
    assert assess_checkpoint(55, 0, 0, load).overall_risk == R.NO_TRAVEL


def test_light_load_unaffected_in_high_wind_band():
    assert assess_checkpoint(44.9, 0, 0, 20_000).overall_risk == R.HIGH
    assert assess_checkpoint(54.9, 0, 0, 20_000).overall_risk == R.SEVERE


def test_load_rules_below_35mph_never_apply():
    assert apply_load_rules(34.9, 100_000).level is None


def test_load_rule_cannot_downgrade_worse_precipitation():
    # heavy rain (No Travel) + wind 40 mph/45k lb (Severe by load rule) -> stays No Travel
    assert assess_checkpoint(40, 1.5, 0, 45_000).overall_risk == R.NO_TRAVEL


def test_overall_is_highest_of_components():
    r = assess_checkpoint(10, 0.3, 2.5, 10_000)
    assert (r.wind_risk, r.rain_risk, r.snow_risk, r.overall_risk) == (R.LOW, R.HIGH, R.SEVERE, R.SEVERE)


def test_partial_data_uses_available_components():
    r = assess_checkpoint(None, 0.3, None, 10_000)
    assert r.overall_risk == R.HIGH and r.wind_risk is None
