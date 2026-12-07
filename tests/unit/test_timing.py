"""Timing models are skewed, bounded and reproducible."""

from __future__ import annotations

import random

from zealium.human.trajectory import (
    MAX_DWELL,
    MAX_FLIGHT,
    MAX_HOVER,
    MIN_DWELL,
    MIN_FLIGHT,
    MIN_HOVER,
    dwell,
    flight,
    hover_dwell,
)


def _ks_uniform(samples: list[float], low: float, high: float) -> float:
    ordered = sorted(samples)
    count = len(ordered)
    width = high - low
    distance = 0.0
    for index, value in enumerate(ordered, start=1):
        cdf = (value - low) / width
        distance = max(distance, index / count - cdf, cdf - (index - 1) / count)
    return distance


def test_samples_stay_in_bounds() -> None:
    rng = random.Random(11)
    holds = [dwell(rng) for _ in range(500)]
    gaps = [flight(rng) for _ in range(500)]
    hovers = [hover_dwell(rng) for _ in range(500)]
    assert min(holds) >= MIN_DWELL and max(holds) <= MAX_DWELL
    assert min(gaps) >= MIN_FLIGHT and max(gaps) <= MAX_FLIGHT
    assert min(hovers) >= MIN_HOVER and max(hovers) <= MAX_HOVER


def test_timing_is_not_uniform() -> None:
    rng = random.Random(7)
    skewed = [dwell(rng) for _ in range(600)]
    uniform = [rng.uniform(MIN_DWELL, MAX_DWELL) for _ in range(600)]
    skewed_distance = _ks_uniform(skewed, MIN_DWELL, MAX_DWELL)
    uniform_distance = _ks_uniform(uniform, MIN_DWELL, MAX_DWELL)
    assert skewed_distance > uniform_distance * 1.5
    assert skewed_distance > 0.06


def test_seeded_samples_repeat() -> None:
    first = [dwell(random.Random(3)) for _ in range(3)]
    second = [dwell(random.Random(3)) for _ in range(3)]
    assert first == second
