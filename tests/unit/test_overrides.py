"""Per-session overrides: only what differs from the host is sent."""

from __future__ import annotations

import asyncio

from zealium.identity.apply import apply_overrides
from zealium.identity.facts import HostFacts
from zealium.types import Identity

HOST = HostFacts(
    os="linux",
    arch="x86_64",
    chrome_major=158,
    timezone="UTC",
    locale="en-US",
    languages=("en-US", "en"),
)


class RecordingSession:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict | None]] = []

    async def send(self, method: str, params: dict | None = None, *, timeout: float | None = None):
        self.calls.append((method, params))
        return {}


def test_matching_identity_sends_nothing() -> None:
    async def scenario() -> None:
        session = RecordingSession()
        await apply_overrides(session, Identity(timezone="UTC", locale="en-US"), HOST)
        assert session.calls == []

    asyncio.run(scenario())


def test_differing_timezone_and_locale_are_overridden() -> None:
    async def scenario() -> None:
        session = RecordingSession()
        identity = Identity(timezone="Europe/Lisbon", locale="pt-PT")
        await apply_overrides(session, identity, HOST)
        assert ("Emulation.setTimezoneOverride", {"timezoneId": "Europe/Lisbon"}) in session.calls
        assert ("Emulation.setLocaleOverride", {"locale": "pt-PT"}) in session.calls

    asyncio.run(scenario())
