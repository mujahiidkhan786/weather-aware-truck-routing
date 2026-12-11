"""Checkpoint-level weather risk classification.

Threshold convention (documented in README):
  * Every category INCLUDES its lower threshold and EXCLUDES its upper one.
  * Wind "No Travel" is >= 55 mph (inclusive, as printed).
  * Rain/Snow "No Travel" is strictly greater than 1.00 / 3.0 (as printed), so exactly
    1.00 in/hr is Severe and exactly 3.0 in/hr is Severe.
"""
from dataclasses import dataclass

from ..constants import RiskLevel
from .load_rules import apply_load_rules


@dataclass(frozen=True)
class Thresholds:
    moderate: float
    high: float
    severe: float
    no_travel: float
    no_travel_inclusive: bool


WIND = Thresholds(moderate=25, high=35, severe=45, no_travel=55, no_travel_inclusive=True)
RAIN = Thresholds(moderate=0.10, high=0.25, severe=0.50, no_travel=1.00, no_travel_inclusive=False)
SNOW = Thresholds(moderate=0.5, high=1.0, severe=2.0, no_travel=3.0, no_travel_inclusive=False)


def _classify(value: float | None, t: Thresholds) -> RiskLevel | None:
    if value is None:
        return None
    value = round(float(value), 4)  # remove float noise from unit conversion
    if value > t.no_travel or (t.no_travel_inclusive and value == t.no_travel):
        return RiskLevel.NO_TRAVEL
    if value >= t.severe:
        return RiskLevel.SEVERE
    if value >= t.high:
        return RiskLevel.HIGH
    if value >= t.moderate:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def classify_wind(mph: float | None) -> RiskLevel | None:
    return _classify(mph, WIND)


def classify_rain(inches_per_hour: float | None) -> RiskLevel | None:
    return _classify(inches_per_hour, RAIN)


def classify_snow(inches_per_hour: float | None) -> RiskLevel | None:
    return _classify(inches_per_hour, SNOW)


@dataclass(frozen=True)
class CheckpointRisk:
    wind_risk: RiskLevel | None  # base wind table only
    rain_risk: RiskLevel | None
    snow_risk: RiskLevel | None
    load_adjusted_wind_risk: RiskLevel | None  # wind after load rules
    overall_risk: RiskLevel | None  # max(load-adjusted wind, rain, snow); None = no weather data
    load_rule: str | None  # explanation when a load rule raised the risk


def assess_checkpoint(
    wind_mph: float | None,
    rain_in_per_hr: float | None,
    snow_in_per_hr: float | None,
    load_weight_lbs: float,
) -> CheckpointRisk:
    wind = classify_wind(wind_mph)
    rain = classify_rain(rain_in_per_hr)
    snow = classify_snow(snow_in_per_hr)

    load = apply_load_rules(wind_mph, load_weight_lbs)
    adjusted_wind = wind
    applied_rule = None
    if load.level is not None and (wind is None or load.level > wind):
        adjusted_wind, applied_rule = load.level, load.rule  # never downgrade

    known = [lvl for lvl in (adjusted_wind, rain, snow) if lvl is not None]
    overall = max(known) if known else None
    return CheckpointRisk(wind, rain, snow, adjusted_wind, overall, applied_rule)
