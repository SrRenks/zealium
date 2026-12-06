"""Input models: trajectory shape, keystroke mapping, controller events."""

from __future__ import annotations

import asyncio
import random

import pytest

from zealium.human import HumanInput, Point, strokes_for, trajectory


class RecordingSession:
    def __init__(self) -> None:
        self.events: list[dict] = []

    async def send(self, method: str, params: dict | None = None, *, timeout: float | None = None):
        self.events.append({"method": method, **(params or {})})
        return {}


def test_trajectory_reaches_the_target() -> None:
    points = trajectory(Point(0, 0), Point(100, 50), random.Random(7))
    assert len(points) >= 12
    assert abs(points[-1].x - 100) < 3
    assert abs(points[-1].y - 50) < 3


def test_keystrokes_map_keys_and_shift() -> None:
    strokes = strokes_for("aA1 ", random.Random(3))
    assert [stroke.key for stroke in strokes] == ["a", "A", "1", " "]
    assert [stroke.code for stroke in strokes] == ["KeyA", "KeyA", "Digit1", "Space"]
    assert [stroke.shift for stroke in strokes] == [False, True, False, False]


def test_unsupported_character_is_refused() -> None:
    with pytest.raises(ValueError):
        strokes_for("é", random.Random(1))


def test_controller_types_and_clicks() -> None:
    async def scenario() -> None:
        session = RecordingSession()
        human = HumanInput(session, rng=random.Random(2), speed=1000)
        await human.type_text("a")
        assert [event["type"] for event in session.events] == ["keyDown", "keyUp"]
        assert session.events[0]["key"] == "a"
        session.events.clear()
        await human.click(40, 50)
        types = [event["type"] for event in session.events]
        assert types[-2:] == ["mousePressed", "mouseReleased"]
        assert session.events[-1]["x"] == 40
        assert session.events[-1]["y"] == 50

    asyncio.run(scenario())

def test_scroll_is_segmented_and_sums_to_the_requested_delta() -> None:
    import asyncio

    from zealium.human.controller import HumanInput

    class Recorder:
        def __init__(self) -> None:
            self.sent = []

        async def send(self, method, params=None, timeout=None):
            self.sent.append((method, params or {}))
            return {}

    recorder = Recorder()

    async def scenario() -> None:
        human = HumanInput(recorder, rng=__import__("random").Random(4))
        await human.scroll(300)

    asyncio.run(scenario())
    wheels = [
        params
        for method, params in recorder.sent
        if method == "Input.dispatchMouseEvent" and params.get("type") == "mouseWheel"
    ]
    assert len(wheels) >= 3
    assert abs(sum(float(event["deltaY"]) for event in wheels) - 300) < 1.0
