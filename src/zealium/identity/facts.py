"""Facts the identity is derived from.

HostFacts come from the browser once it is running (user agent, screen, WebGL,
timezone). GeoFacts come from the exit IP through a resolver. Neither is a user
preference: they are the truth the identity must agree with.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HostFacts:
    """What the machine and the browser actually are."""

    os: str
    arch: str
    chrome_major: int
    timezone: str
    locale: str
    languages: tuple[str, ...]
    headless: bool = False
    gpu_renderer: str | None = None


@dataclass(frozen=True, slots=True)
class GeoFacts:
    """Where the exit IP is, as reported by a resolver."""

    country: str | None = None
    region: str | None = None
    city: str | None = None
    timezone: str | None = None
    locales: tuple[str, ...] = ()
