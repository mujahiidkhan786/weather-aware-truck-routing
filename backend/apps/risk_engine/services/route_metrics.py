"""Distance-based route risk metrics.

Each checkpoint "owns" the stretch of road closest to it: the interval from the midpoint with
the previous checkpoint to the midpoint with the next one (origin owns from mile 0, destination
owns up to the route's total length). Owned stretches tile the route exactly, so risk miles
always add up to the total distance.
"""
from dataclasses import dataclass, field

from ..constants import RiskLevel


@dataclass(frozen=True)
class MetricCheckpoint:
    distance_miles: float
    risk: RiskLevel | None


@dataclass
class RouteMetrics:
    total_distance_miles: float
    miles_by_level: dict[RiskLevel, float] = field(default_factory=dict)
    unknown_miles: float = 0.0
    average_risk: float | None = None

    @property
    def low_miles(self) -> float:
        return self.miles_by_level.get(RiskLevel.LOW, 0.0)

    @property
    def moderate_miles(self) -> float:
        return self.miles_by_level.get(RiskLevel.MODERATE, 0.0)

    @property
    def high_miles(self) -> float:
        return self.miles_by_level.get(RiskLevel.HIGH, 0.0)

    @property
    def severe_miles(self) -> float:
        return self.miles_by_level.get(RiskLevel.SEVERE, 0.0)

    @property
    def no_travel_miles(self) -> float:
        return self.miles_by_level.get(RiskLevel.NO_TRAVEL, 0.0)

    @property
    def has_no_travel(self) -> bool:
        return self.no_travel_miles > 0


def owned_intervals(distances: list[float], total: float) -> list[tuple[float, float]]:
    """Return (start, end) mile interval owned by each checkpoint."""
    n = len(distances)
    out = []
    for i, d in enumerate(distances):
        start = 0.0 if i == 0 else (distances[i - 1] + d) / 2
        end = total if i == n - 1 else (d + distances[i + 1]) / 2
        out.append((start, max(end, start)))
    return out


def compute_route_metrics(checkpoints: list[MetricCheckpoint], total_distance_miles: float) -> RouteMetrics:
    metrics = RouteMetrics(total_distance_miles=total_distance_miles, miles_by_level={lvl: 0.0 for lvl in RiskLevel})
    if not checkpoints:
        metrics.unknown_miles = total_distance_miles
        return metrics

    intervals = owned_intervals([c.distance_miles for c in checkpoints], total_distance_miles)
    weighted = 0.0
    known_miles = 0.0
    for cp, (start, end) in zip(checkpoints, intervals):
        miles = end - start
        if cp.risk is None:
            metrics.unknown_miles += miles
            continue
        metrics.miles_by_level[cp.risk] += miles
        weighted += int(cp.risk) * miles
        known_miles += miles
    metrics.average_risk = weighted / known_miles if known_miles > 0 else None
    return metrics
