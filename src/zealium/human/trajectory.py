"""Deterministic input models: timing, trajectories and keystrokes.

The models are pure functions with an injectable random source, so tests are
reproducible and the browser-facing controller stays thin.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

MIN_DWELL = 0.045
MAX_DWELL = 0.135
MIN_FLIGHT = 0.035
MAX_FLIGHT = 0.160
MIN_HOVER = 0.03
MAX_HOVER = 0.200


def dwell(rng: random.Random, speed: float = 1.0) -> float:
    """Key hold time in seconds, skewing toward short holds."""

    return _scaled(_bounded(rng.lognormvariate(-2.53, 0.35), MIN_DWELL, MAX_DWELL), speed)


def flight(rng: random.Random, speed: float = 1.0) -> float:
    """Time between key events in seconds, with a long tail."""

    return _scaled(_bounded(rng.lognormvariate(-2.59, 0.42), MIN_FLIGHT, MAX_FLIGHT), speed)


def hover_dwell(rng: random.Random) -> float:
    """A short pause on a target before pressing, for hover intent."""

    return _bounded(rng.lognormvariate(-2.53, 0.40), MIN_HOVER, MAX_HOVER)


def _bounded(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


def idle_gap(rng: random.Random) -> float:
    """A pause between input bursts, long enough to look like reading."""

    return rng.uniform(0.15, 0.9)


def _scaled(seconds: float, speed: float) -> float:
    return seconds / max(speed, 0.1)


@dataclass(frozen=True, slots=True)
class Point:
    x: float
    y: float


def trajectory(
    start: Point,
    end: Point,
    rng: random.Random,
    *,
    steps: int | None = None,
    jitter: float = 1.2,
) -> list[Point]:
    """A cubic path with a perpendicular bow and light jitter."""

    distance = max(((end.x - start.x) ** 2 + (end.y - start.y) ** 2) ** 0.5, 1.0)
    count = steps or max(12, min(40, int(distance / 18)))
    bow = min(24.0, distance * 0.12) * (1 if rng.random() < 0.5 else -1)
    normal_x = -(end.y - start.y) / distance
    normal_y = (end.x - start.x) / distance
    control_one = Point(
        start.x + (end.x - start.x) * 0.3 + normal_x * bow,
        start.y + (end.y - start.y) * 0.3 + normal_y * bow,
    )
    control_two = Point(
        start.x + (end.x - start.x) * 0.7 + normal_x * bow * 0.6,
        start.y + (end.y - start.y) * 0.7 + normal_y * bow * 0.6,
    )
    points: list[Point] = []
    for index in range(1, count + 1):
        t = index / count
        eased = t * t * (3 - 2 * t)
        x = _bezier(start.x, control_one.x, control_two.x, end.x, eased)
        y = _bezier(start.y, control_one.y, control_two.y, end.y, eased)
        wobble = jitter * (1 - abs(eased - 0.5) * 1.2)
        points.append(
            Point(
                x=x + rng.uniform(-wobble, wobble),
                y=y + rng.uniform(-wobble, wobble),
            )
        )
    return points


def _bezier(p0: float, p1: float, p2: float, p3: float, t: float) -> float:
    inverse = 1 - t
    return (
        inverse**3 * p0
        + 3 * inverse**2 * t * p1
        + 3 * inverse * t**2 * p2
        + t**3 * p3
    )
