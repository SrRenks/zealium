"""Warm-up plans validate and reject impossible values."""

from __future__ import annotations

import pytest

from zealium.warmup import WarmupPlan, WarmupSite, validate


def test_valid_plan_passes() -> None:
    validate(WarmupPlan(sites=(WarmupSite("https://example.test/"),)))


def test_empty_plan_is_rejected() -> None:
    with pytest.raises(ValueError):
        validate(WarmupPlan(sites=()))


def test_non_http_url_is_rejected() -> None:
    with pytest.raises(ValueError):
        validate(WarmupPlan(sites=(WarmupSite("file:///tmp/x"),)))


def test_extreme_dwell_is_rejected() -> None:
    with pytest.raises(ValueError):
        validate(WarmupPlan(sites=(WarmupSite("https://example.test/", dwell=600),)))
