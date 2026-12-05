"""Resolve a declared identity against host facts and exit geo.

Explicit fields win, then the exit geo, then the host. The resolved identity is
validated before it is returned, so a caller cannot accidentally launch with a
contradiction. The seed is derived from the profile name when the caller omits
it, which keeps fingerprint seeds deterministic across restarts.
"""

from __future__ import annotations

import hashlib
from dataclasses import replace

from ..types import Identity
from .constraints import validate
from .facts import GeoFacts, HostFacts


def resolve(
    name: str,
    identity: Identity,
    host: HostFacts,
    geo: GeoFacts | None = None,
) -> Identity:
    """Return the identity with every unset field filled from facts."""

    locale = identity.locale or _explicit_language(identity) or _first_locale(geo) or host.locale
    resolved = replace(
        identity,
        seed=identity.seed or _default_seed(name),
        os=_pick(identity.os, host.os),
        arch=_pick(identity.arch, host.arch),
        chrome_major=identity.chrome_major or host.chrome_major,
        locale=locale,
        languages=identity.languages or _languages(locale, host),
        timezone=identity.timezone or _geo_timezone(geo) or host.timezone,
    )
    validate(resolved, host, geo)
    return resolved


def _pick(value: str, fallback: str) -> str:
    return fallback if value == "auto" else value


def _first_locale(geo: GeoFacts | None) -> str | None:
    if geo is None or not geo.locales:
        return None
    return geo.locales[0]


def _geo_timezone(geo: GeoFacts | None) -> str | None:
    return geo.timezone if geo is not None else None


def _explicit_language(identity: Identity) -> str | None:
    return identity.languages[0] if identity.languages else None


def _languages(locale: str, host: HostFacts) -> tuple[str, ...]:
    if host.languages and host.locale.lower() == locale.lower():
        return host.languages
    primary = locale.split("-", 1)[0]
    return (locale, primary) if primary != locale else (locale,)


def _default_seed(name: str) -> str:
    return hashlib.sha256(name.encode("utf-8")).hexdigest()[:16]
