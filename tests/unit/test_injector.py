"""Injector: patches are registered at document start, in order."""

from __future__ import annotations

import asyncio

from zealium.stealth import Injector, Patch


class RecordingSession:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    async def send(self, method: str, params: dict | None = None, *, timeout: float | None = None):
        self.calls.append((method, params or {}))
        return {}


def test_patches_are_registered_in_order() -> None:
    async def scenario() -> None:
        session = RecordingSession()
        injector = Injector([Patch("first", "1;"), Patch("second", "2;")])
        await injector.apply(session)
        assert [call[0] for call in session.calls] == [
            "Page.addScriptToEvaluateOnNewDocument",
            "Page.addScriptToEvaluateOnNewDocument",
        ]
        assert [call[1]["source"] for call in session.calls] == ["1;", "2;"]

    asyncio.run(scenario())


def test_empty_injector_sends_nothing() -> None:
    async def scenario() -> None:
        session = RecordingSession()
        await Injector().apply(session)
        assert session.calls == []

    asyncio.run(scenario())
