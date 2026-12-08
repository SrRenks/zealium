"""Every pointer and key event carries a CDP timestamp."""

from __future__ import annotations

import asyncio
import random
import time

from zealium.human.controller import HumanInput


class FakeSession:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict]] = []

    async def send(self, method: str, params: dict | None = None, **_: object) -> dict:
        self.events.append((method, params or {}))
        return {}


def test_input_events_have_timestamps() -> None:
    async def scenario() -> None:
        session = FakeSession()
        human = HumanInput(session, rng=random.Random(2), speed=50.0)
        started = time.time()
        await human.click(20.0, 20.0)
        await human.type_text("a")
        finished = time.time()
        events = [
            params
            for method, params in session.events
            if method in ("Input.dispatchMouseEvent", "Input.dispatchKeyEvent")
        ]
        assert events
        timestamps = [params["timestamp"] for params in events]
        assert all(isinstance(value, float) for value in timestamps)
        assert all(started <= value <= finished + 1.0 for value in timestamps)
        assert timestamps == sorted(timestamps)

    asyncio.run(scenario())
