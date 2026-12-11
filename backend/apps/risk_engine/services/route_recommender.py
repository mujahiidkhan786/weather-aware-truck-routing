"""Route ranking. Lexicographic, exactly as the assessment prescribes:

  1. fewest Severe miles  2. fewest High miles  3. lowest average risk  4. shortest travel time

No weighted score is used, so travel time can never outweigh a higher-priority safety metric.

The assessment does not say how "No Travel" miles affect ranking. The behaviour is configurable
(settings.NO_TRAVEL_RANKING_POLICY) and ALWAYS surfaced as a warning:
  strict_spec (default)  -> keys exactly as printed; No Travel is only flagged, never silently re-ranked.
  no_travel_first        -> fewest No Travel miles is prepended as the top priority.
  no_travel_as_severe    -> No Travel miles are added to the Severe-miles key.
"""
from dataclasses import dataclass, field

from .route_metrics import RouteMetrics

POLICIES = ("strict_spec", "no_travel_first", "no_travel_as_severe")
_UNKNOWN_AVERAGE = float("inf")  # routes without weather data sort last on the average-risk key


@dataclass(frozen=True)
class RouteSummary:
    route_id: str
    name: str
    metrics: RouteMetrics
    travel_minutes: float


@dataclass
class Recommendation:
    recommended_route_id: str | None
    ranking: list[dict] = field(default_factory=list)
    reason: str = ""
    policy: str = "strict_spec"
    warnings: list[str] = field(default_factory=list)
    risk_comparison: list[dict] = field(default_factory=list)
    time_comparison: list[dict] = field(default_factory=list)


def _keys(route: RouteSummary, policy: str) -> tuple[tuple, list[str]]:
    m = route.metrics
    avg = m.average_risk if m.average_risk is not None else _UNKNOWN_AVERAGE
    severe = m.severe_miles + (m.no_travel_miles if policy == "no_travel_as_severe" else 0.0)
    values = [round(severe, 3), round(m.high_miles, 3), round(avg, 4) if avg != _UNKNOWN_AVERAGE else avg,
              round(route.travel_minutes, 2)]
    names = ["Severe miles", "High-risk miles", "average risk", "travel time"]
    if policy == "no_travel_as_severe":
        names[0] = "Severe + No Travel miles"
    if policy == "no_travel_first":
        values.insert(0, round(m.no_travel_miles, 3))
        names.insert(0, "No Travel miles")
    return tuple(values), names


def _fmt(name: str, value: float) -> str:
    if value == _UNKNOWN_AVERAGE:
        return "n/a"
    if "time" in name:
        return f"{value:.0f} min"
    if "miles" in name:
        return f"{value:.1f} mi"
    return f"{value:.2f}"


def recommend_routes(routes: list[RouteSummary], policy: str = "strict_spec") -> Recommendation:
    if policy not in POLICIES:
        raise ValueError(f"Unknown no-travel ranking policy: {policy}")
    rec = Recommendation(recommended_route_id=None, policy=policy)
    if not routes:
        rec.reason = "No routes available."
        return rec

    scored = sorted(((_keys(r, policy), r) for r in routes), key=lambda item: item[0][0])
    names = scored[0][0][1]
    winner_keys, winner = scored[0][0][0], scored[0][1]
    rec.recommended_route_id = winner.route_id

    for rank, ((values, _), route) in enumerate(scored, start=1):
        rec.ranking.append(
            {"rank": rank, "route_id": route.route_id, "name": route.name,
             "sort_key": [None if v == _UNKNOWN_AVERAGE else v for v in values]}
        )
    for route in routes:
        m = route.metrics
        rec.risk_comparison.append(
            {"route_id": route.route_id, "name": route.name, "severe_miles": round(m.severe_miles, 1),
             "high_miles": round(m.high_miles, 1), "no_travel_miles": round(m.no_travel_miles, 1),
             "average_risk": None if m.average_risk is None else round(m.average_risk, 2)}
        )
        rec.time_comparison.append(
            {"route_id": route.route_id, "name": route.name, "travel_minutes": round(route.travel_minutes),
             "minutes_vs_fastest": round(route.travel_minutes - min(r.travel_minutes for r in routes))}
        )

    # Explain: find the first key on which the winner beats the runner-up.
    if len(scored) == 1:
        rec.reason = f"{winner.name} is the only route available."
    else:
        runner_keys, runner = scored[1][0][0], scored[1][1]
        for i, (w, r) in enumerate(zip(winner_keys, runner_keys)):
            if w != r:
                rec.reason = (
                    f"{winner.name} is recommended: it has a lower {names[i]} than {runner.name} "
                    f"({_fmt(names[i], w)} vs {_fmt(names[i], r)}), decided at priority {i + 1} of {len(names)}."
                )
                if i > 0:
                    earlier = ", ".join(names[:i])
                    rec.reason += f" Routes were tied on {earlier}."
                break
        else:
            rec.reason = f"{winner.name} is recommended: routes are tied on every metric."

    for r in routes:
        m = r.metrics
        if m.has_no_travel:
            rec.warnings.append(f"{r.name} contains {m.no_travel_miles:.1f} mi of No Travel conditions.")
        if m.unknown_miles > 0.05:
            rec.warnings.append(f"{r.name} has {m.unknown_miles:.1f} mi without forecast data (excluded from risk averages).")
    if winner.metrics.has_no_travel:
        clear = [r.name for r in routes if not r.metrics.has_no_travel]
        if clear and policy == "strict_spec":
            rec.warnings.append(
                f"The recommended route contains No Travel conditions while {', '.join(clear)} does not. "
                "The assessment ranking does not prioritise No Travel miles; set "
                "NO_TRAVEL_RANKING_POLICY=no_travel_first to rank them first."
            )
        elif not clear:
            rec.warnings.append("Every route contains No Travel conditions at the selected departure time. Consider delaying departure.")
    return rec
