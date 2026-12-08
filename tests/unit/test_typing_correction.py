"""The typo path emits a wrong character, backspace and the correct one."""

from __future__ import annotations

import asyncio
import random

from zealium.human.controller import HumanInput


class FakeSession:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict]] = []

    async def send(self, method: str, params: dict | None = None, **_: object) -> dict:
        self.events.append((method, params or {}))
        return {}


def test_typo_emits_correction() -> None:
    async def scenario() -> None:
        session = FakeSession()
        human = HumanInput(session, rng=random.Random(1))
        await human.type_text("a", typo_rate=1.0)
        keys = [params.get("key") for method, params in session.events if method == "Input.dispatchKeyEvent"]
        assert keys[0] == "b"
        assert "Backspace" in keys
        assert keys[-1] == "a"

    asyncio.run(scenario())


def test_typo_rate_is_bounded() -> None:
    human = HumanInput(FakeSession())
    try:
        asyncio.run(human.type_text("a", typo_rate=1.5))
    except ValueError:
        return
    raise AssertionError("typo_rate 1.5 should be rejected")
