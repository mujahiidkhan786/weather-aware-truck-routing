"""Load-dependent wind rules (assessment "Load rules").

* wind >= 55 mph                 -> No Travel for any load       (also covered by the base wind table)
* 45 <= wind < 55 and load > 30,000 lb -> No Travel
* 35 <= wind < 45 and load > 40,000 lb -> Severe

Load comparisons are strictly greater-than. Rules can only RAISE risk, never lower it.
"""
from dataclasses import dataclass

from ..constants import RiskLevel

HEAVY_LOAD_NO_TRAVEL_WIND_MPH = 45.0
HEAVY_LOAD_NO_TRAVEL_LBS = 30_000
VERY_HEAVY_LOAD_SEVERE_WIND_MPH = 35.0
VERY_HEAVY_LOAD_SEVERE_LBS = 40_000
ANY_LOAD_NO_TRAVEL_WIND_MPH = 55.0


@dataclass(frozen=True)
class LoadRuleResult:
    level: RiskLevel | None  # minimum risk imposed by a load rule; None if no rule applies
    rule: str | None  # human-readable explanation


def apply_load_rules(wind_mph: float | None, load_weight_lbs: float) -> LoadRuleResult:
    if wind_mph is None:
        return LoadRuleResult(None, None)
    if wind_mph >= ANY_LOAD_NO_TRAVEL_WIND_MPH:
        return LoadRuleResult(RiskLevel.NO_TRAVEL, "Wind of 55 mph or more: No Travel for any load")
    if wind_mph >= HEAVY_LOAD_NO_TRAVEL_WIND_MPH and load_weight_lbs > HEAVY_LOAD_NO_TRAVEL_LBS:
        return LoadRuleResult(RiskLevel.NO_TRAVEL, "Wind 45-54 mph with a load over 30,000 lb: No Travel")
    if wind_mph >= VERY_HEAVY_LOAD_SEVERE_WIND_MPH and load_weight_lbs > VERY_HEAVY_LOAD_SEVERE_LBS:
        return LoadRuleResult(RiskLevel.SEVERE, "Wind 35-44 mph with a load over 40,000 lb: Severe")
    return LoadRuleResult(None, None)
