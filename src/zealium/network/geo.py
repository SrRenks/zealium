"""Resolve where the exit IP is.

No network call belongs in this module yet. A resolver returns what it knows
(or nothing), and the identity layer derives only from facts it was given. The
geo database and the exit-IP probe arrive with the proxy relay.
"""

from __future__ import annotations

import os
from typing import Protocol

from ..identity.facts import GeoFacts


class GeoResolver(Protocol):
    """A source of exit-IP geography."""

    async def resolve(self) -> GeoFacts | None: ...


class StaticGeo:
    """A resolver that returns fixed facts, for tests and explicit setups."""

    def __init__(self, geo: GeoFacts | None) -> None:
        self._geo = geo

    async def resolve(self) -> GeoFacts | None:
        return self._geo


class EnvGeoResolver:
    """Read geography from the environment.

    ``ZEALIUM_GEO_COUNTRY``, ``ZEALIUM_GEO_TZ`` and ``ZEALIUM_GEO_LOCALES``
    (comma separated). Unset variables produce no facts, never a guess.
    """

    async def resolve(self) -> GeoFacts | None:
        country = os.environ.get("ZEALIUM_GEO_COUNTRY") or None
        timezone = os.environ.get("ZEALIUM_GEO_TZ") or None
        raw_locales = os.environ.get("ZEALIUM_GEO_LOCALES", "")
        locales = tuple(item.strip() for item in raw_locales.split(",") if item.strip())
        if not any((country, timezone, locales)):
            return None
        return GeoFacts(country=country, timezone=timezone, locales=locales)
