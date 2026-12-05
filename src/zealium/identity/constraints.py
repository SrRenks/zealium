"""Constraint checks for a resolved identity.

The checks are intentionally conservative: platform, browser major and timezone
are hard facts that a page can cross-check, so a contradiction is refused. A
language preference that differs from the exit country is allowed, because
people browse in a second language all the time; it is only required to be
internally consistent.
"""

from __future__ import annotations

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ..errors import IdentityConflict
from ..types import Identity
from .facts import GeoFacts, HostFacts

_OPERATING_SYSTEMS = frozenset({"windows", "macos", "linux"})
_ARCHITECTURES = frozenset({"x86_64", "arm64"})
_WEBRTC_MODES = frozenset({"proxy", "disable", "real"})
_SEED_MODES = frozenset({"stable", "off"})


def violations(identity: Identity, host: HostFacts, geo: GeoFacts | None = None) -> list[str]:
    """Return every contradiction between the identity and the facts."""

    problems = [
        *_platform_problems(identity, host),
        *_browser_problems(identity, host),
        *_language_problems(identity),
        *_timezone_problems(identity, geo),
        *_feature_problems(identity),
    ]
    return problems


def validate(identity: Identity, host: HostFacts, geo: GeoFacts | None = None) -> None:
    """Raise IdentityConflict unless the identity agrees with the facts."""

    problems = violations(identity, host, geo)
    if problems and not identity.allow_incoherent:
        raise IdentityConflict(
            "identity contradicts the host or exit: " + "; ".join(problems),
            context={"violations": problems},
        )


def _platform_problems(identity: Identity, host: HostFacts) -> list[str]:
    problems: list[str] = []
    if identity.os != "auto":
        if identity.os not in _OPERATING_SYSTEMS:
            problems.append(f"unknown operating system {identity.os!r}")
        elif identity.os != host.os:
            problems.append(f"identity claims {identity.os} but the host is {host.os}")
    if identity.arch != "auto":
        if identity.arch not in _ARCHITECTURES:
            problems.append(f"unknown architecture {identity.arch!r}")
        elif identity.arch != host.arch:
            problems.append(f"identity claims {identity.arch} but the host is {host.arch}")
    return problems


def _browser_problems(identity: Identity, host: HostFacts) -> list[str]:
    if identity.chrome_major is None:
        return []
    if identity.chrome_major != host.chrome_major:
        return [f"identity claims Chrome {identity.chrome_major} but the browser is {host.chrome_major}"]
    return []


def _language_problems(identity: Identity) -> list[str]:
    if not identity.locale or not identity.languages:
        return []
    primary = identity.locale.split("-", 1)[0].lower()
    first = identity.languages[0].split("-", 1)[0].lower()
    if primary != first:
        return [f"locale {identity.locale!r} contradicts first language {identity.languages[0]!r}"]
    return []


def _timezone_problems(identity: Identity, geo: GeoFacts | None) -> list[str]:
    if not identity.timezone:
        return []
    try:
        ZoneInfo(identity.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        return [f"unknown timezone {identity.timezone!r}"]
    if geo is not None and geo.timezone and geo.timezone != identity.timezone:
        return [f"identity timezone {identity.timezone!r} contradicts exit timezone {geo.timezone!r}"]
    return []


def _feature_problems(identity: Identity) -> list[str]:
    problems: list[str] = []
    if identity.webrtc not in _WEBRTC_MODES:
        problems.append(f"unknown webrtc mode {identity.webrtc!r}")
    if identity.canvas not in _SEED_MODES:
        problems.append(f"unknown canvas mode {identity.canvas!r}")
    if identity.audio not in _SEED_MODES:
        problems.append(f"unknown audio mode {identity.audio!r}")
    return problems
