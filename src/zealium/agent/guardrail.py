"""Guardrails: where a task is allowed to go and how much it may do.

The check runs before navigation, so a disallowed domain never receives a
request from the browser. Failure is explicit; there is no silent downgrade.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from ..errors import PolicyViolation
from ..types import Policy


def ensure_allowed(url: str, policy: Policy) -> None:
    """Raise PolicyViolation unless the URL passes the domain rules."""

    host = (urlsplit(url).hostname or "").lower()
    if policy.deny_domains and _matches(host, policy.deny_domains):
        raise PolicyViolation(
            f"domain {host!r} is denied by policy",
            context={"url": url, "host": host},
        )
    if policy.allow_domains and not _matches(host, policy.allow_domains):
        raise PolicyViolation(
            f"domain {host!r} is not in the allowlist",
            context={"url": url, "host": host},
        )


def _matches(host: str, domains: tuple[str, ...]) -> bool:
    for domain in domains:
        candidate = domain.lower().lstrip(".")
        if host == candidate or host.endswith("." + candidate):
            return True
    return False
