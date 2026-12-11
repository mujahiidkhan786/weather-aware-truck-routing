"""Risk vocabulary shared by the whole backend."""
from enum import IntEnum


class RiskLevel(IntEnum):
    """Numeric value doubles as the weight used for the distance-weighted average risk."""

    LOW = 1
    MODERATE = 2
    HIGH = 3
    SEVERE = 4
    NO_TRAVEL = 5

    @property
    def label(self) -> str:
        return {1: "Low", 2: "Moderate", 3: "High", 4: "Severe", 5: "No Travel"}[self.value]

    @property
    def key(self) -> str:
        return self.name.lower()


def level_key(level: "RiskLevel | None") -> str | None:
    return level.key if level is not None else None
