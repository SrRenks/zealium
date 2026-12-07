"""Bootstrap summary for repeated benchmark runs."""

from __future__ import annotations

from benchmarks.compare.analyze import bootstrap_mean, summarise


def test_bootstrap_interval_contains_mean() -> None:
    result = bootstrap_mean([0.5, 0.6, 0.7, 0.8, 0.9])
    assert result["n"] == 5
    assert result["low"] <= result["mean"] <= result["high"]


def test_paired_difference_uses_the_same_trial_order() -> None:
    data = {
        "runs": [
            {"tool": "zealium", "trial": 1, "scenario": {"score": 0.9}},
            {"tool": "other", "trial": 1, "scenario": {"score": 0.8}},
            {"tool": "zealium", "trial": 2, "scenario": {"score": 0.9}},
            {"tool": "other", "trial": 2, "scenario": {"score": 0.85}},
        ]
    }
    summary = summarise(data)
    paired = summary["paired"]["other"]
    assert paired["mean"] == -0.075
