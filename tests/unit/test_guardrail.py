"""Guardrails: allowlist and denylist are checked before navigation."""

from __future__ import annotations

import pytest

from zealium.agent import ensure_allowed
from zealium.errors import PolicyViolation
from zealium.types import Policy


def test_denied_domain_raises() -> None:
    with pytest.raises(PolicyViolation):
        ensure_allowed("https://ads.example.com/x", Policy(deny_domains=("example.com",)))


def test_allowlist_permits_subdomains() -> None:
    ensure_allowed("https://app.example.com/x", Policy(allow_domains=("example.com",)))


def test_allowlist_rejects_other_domains() -> None:
    with pytest.raises(PolicyViolation):
        ensure_allowed("https://other.test/x", Policy(allow_domains=("example.com",)))
