import pytest

from apps.risk_engine.constants import RiskLevel as R
from apps.risk_engine.services.risk_calculator import assess_checkpoint, classify_rain, classify_snow, classify_wind


@pytest.mark.parametrize("mph,expected", [
    (0, R.LOW), (24, R.LOW), (24.99, R.LOW), (25, R.MODERATE), (34.9, R.MODERATE), (35, R.HIGH),
    (44.9, R.HIGH), (45, R.SEVERE), (54.9, R.SEVERE), (55, R.NO_TRAVEL), (80, R.NO_TRAVEL),
])
def test_wind_thresholds(mph, expected):
    assert classify_wind(mph) == expected


@pytest.mark.parametrize("rate,expected", [
    (0, R.LOW), (0.05, R.LOW), (0.0999, R.LOW), (0.10, R.MODERATE), (0.249, R.MODERATE), (0.25, R.HIGH), (0.30, R.HIGH),
    (0.50, R.SEVERE), (0.60, R.SEVERE), (1.00, R.SEVERE),  # >1.00 is No Travel, so exactly 1.00 stays Severe
    (1.01, R.NO_TRAVEL),
])
def test_rain_thresholds(rate, expected):
    assert classify_rain(rate) == expected


@pytest.mark.parametrize("rate,expected", [
    (0, R.LOW), (0.2, R.LOW), (0.5, R.MODERATE), (0.99, R.MODERATE), (1.0, R.HIGH), (1.2, R.HIGH),
    (2.0, R.SEVERE), (2.5, R.SEVERE), (3.0, R.SEVERE), (3.1, R.NO_TRAVEL),
])
def test_snow_thresholds(rate, expected):
    assert classify_snow(rate) == expected


def test_float_noise_does_not_change_boundary():
    assert classify_rain(0.1 - 1e-12) == R.MODERATE
    assert classify_wind(24.99999999999) == R.MODERATE  # float noise rounds to exactly 25.0


def test_missing_values_are_unknown_not_low():
    assert classify_wind(None) is None
    assert classify_rain(None) is None
    assert classify_snow(None) is None
    assert assess_checkpoint(None, None, None, 80_000).overall_risk is None
