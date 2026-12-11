"""Checkpoint generation: positions at fixed cumulative-mile intervals with ETA offsets.

Distances are measured along the route geometry (great-circle between vertices). ETA offsets
come from interpolating the provider's per-vertex cumulative travel time, so checkpoints that
fall inside a segment are timed proportionally within that segment.
"""
from dataclasses import dataclass

from .geometry import Coord, interpolate_along

MIN_FINAL_GAP_MILES = 0.5  # a regular checkpoint closer than this to the destination is merged into it


@dataclass(frozen=True)
class RawCheckpoint:
    sequence: int
    latitude: float
    longitude: float
    distance_miles: float
    eta_offset_seconds: float
    is_origin: bool = False
    is_destination: bool = False


def generate_checkpoints(
    coords: list[Coord],
    cum_miles: list[float],
    cum_seconds: list[float],
    interval_miles: float,
) -> list[RawCheckpoint]:
    if interval_miles <= 0:
        raise ValueError("interval_miles must be positive")
    total = cum_miles[-1]
    distances = [0.0]
    k = 1
    while k * interval_miles < total - MIN_FINAL_GAP_MILES:
        distances.append(k * interval_miles)
        k += 1
    distances.append(total)  # destination (also covers the final partial interval)

    result = []
    for i, d in enumerate(distances):
        (lon, lat), secs = interpolate_along(coords, cum_miles, d, cum_seconds)
        result.append(
            RawCheckpoint(
                sequence=i, latitude=lat, longitude=lon, distance_miles=d, eta_offset_seconds=secs,
                is_origin=i == 0, is_destination=i == len(distances) - 1,
            )
        )
    return result
