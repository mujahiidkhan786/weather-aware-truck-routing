"""Optional rest breaks and fuel stops.

Simulates a driver along the route's DRIVING timeline (`cumulative_seconds`) and inserts stops:

* 30-minute break once `HOS_BREAK_AFTER_HOURS` of driving have accumulated since the last break/rest;
* 10-hour rest when `HOS_DRIVING_LIMIT_HOURS` of driving or the `HOS_WINDOW_HOURS` elapsed on-duty window
  (stops count towards the window) is reached;
* a short fuel stop every `FUEL_STOP_INTERVAL_MILES`.

Simplified: US property-carrying rules only, no sleeper-berth splits, no 60/70-hour cycle and no adverse-driving
exceptions. It is a planning aid, NOT a compliance tool. Stops are always optional (off by default).
"""
from dataclasses import dataclass

from django.conf import settings

from .geometry import Coord, interpolate_along

MAX_STOPS = 200  # safety net against misconfiguration
_INF = float("inf")


@dataclass(frozen=True)
class StopRules:
    break_after: float
    break_seconds: float
    driving_limit: float
    window: float
    off_duty: float
    fuel_miles: float
    fuel_seconds: float

    @classmethod
    def from_settings(cls) -> "StopRules":
        h = 3600.0
        return cls(
            break_after=settings.HOS_BREAK_AFTER_HOURS * h, break_seconds=settings.HOS_BREAK_MINUTES * 60,
            driving_limit=settings.HOS_DRIVING_LIMIT_HOURS * h, window=settings.HOS_WINDOW_HOURS * h,
            off_duty=settings.HOS_OFF_DUTY_HOURS * h, fuel_miles=settings.FUEL_STOP_INTERVAL_MILES,
            fuel_seconds=settings.FUEL_STOP_MINUTES * 60,
        )


@dataclass(frozen=True)
class PlannedStop:
    kind: str  # "break" | "rest" | "fuel"
    reason: str
    driving_seconds: float  # driving time elapsed when the truck stops
    distance_miles: float
    latitude: float
    longitude: float
    duration_seconds: float
    delay_before_seconds: float  # stop time accumulated BEFORE this stop (wall offset = driving + delay)


def plan_stops(coords: list[Coord], cum_miles: list[float], cum_seconds: list[float], rules: StopRules | None = None) -> list[PlannedStop]:
    rules = rules or StopRules.from_settings()
    total_seconds, total_miles = cum_seconds[-1], cum_miles[-1]
    stops: list[PlannedStop] = []
    drive = delay = since_break = since_reset = window_start = 0.0
    next_fuel = rules.fuel_miles if rules.fuel_miles > 0 else _INF

    while len(stops) < MAX_STOPS:
        wall = drive + delay
        t_fuel = _INF
        if next_fuel < total_miles - 5:  # no fuel stop within 5 mi of the destination
            t_fuel = max(drive, interpolate_along(coords, cum_miles, next_fuel, cum_seconds)[1])
        t, _, kind, reason = min([
            (drive + max(0.0, rules.driving_limit - since_reset), 0, "rest", f"{rules.driving_limit / 3600:g}-hour driving limit reached"),
            (drive + max(0.0, rules.window - (wall - window_start)), 0, "rest", f"{rules.window / 3600:g}-hour on-duty window reached"),
            (drive + max(0.0, rules.break_after - since_break), 1, "break", f"Required break after {rules.break_after / 3600:g} hours of driving"),
            (t_fuel, 2, "fuel", f"Fuel stop (about every {rules.fuel_miles:g} mi)"),
        ])
        if t >= total_seconds - 1:  # destination reached before the next stop is needed
            break
        advance = t - drive
        since_break += advance
        since_reset += advance
        drive = t
        (lon, lat), miles = interpolate_along(coords, cum_seconds, drive, cum_miles)
        duration = {"rest": rules.off_duty, "break": rules.break_seconds, "fuel": rules.fuel_seconds}[kind]
        stops.append(PlannedStop(kind, reason, drive, miles, lat, lon, duration, delay))
        delay += duration
        if kind == "rest":
            since_break = since_reset = 0.0
            window_start = drive + delay
        elif kind == "break":
            since_break = 0.0
        else:
            next_fuel += rules.fuel_miles
    return stops


def elapsed_with_stops(driving_seconds: float, stops: list[PlannedStop]) -> float:
    """Wall-clock offset from departure when the truck is `driving_seconds` into its drive (arriving AT a stop's
    location counts as before that stop)."""
    return driving_seconds + sum(s.duration_seconds for s in stops if s.driving_seconds < driving_seconds)


def total_stop_seconds(stops: list[PlannedStop]) -> float:
    return sum(s.duration_seconds for s in stops)
