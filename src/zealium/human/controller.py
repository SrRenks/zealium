"""Action-driven input over CDP, built on the trajectory and typing models.

Nothing here runs in the background. A move, a click or a keystroke happens when
the caller asks for it, and the models add the timing a person would produce.
"""

from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass

from ..cdp.session import Session
from .trajectory import Point, hover_dwell, trajectory
from .typing import Keystroke, strokes_for

_SHIFT_MODIFIER = 8


@dataclass(frozen=True, slots=True)
class _Key:
    key: str
    code: str
    key_code: int


_CONTROL = _Key("Control", "ControlLeft", 17)
_SHIFT = _Key("Shift", "ShiftLeft", 16)
_BACKSPACE = _Key("Backspace", "Backspace", 8)
_TAB = _Key("Tab", "Tab", 9)


class HumanInput:
    """Pointer and keyboard input for one page."""

    def __init__(
        self,
        session: Session,
        *,
        rng: random.Random | None = None,
        speed: float = 1.0,
    ) -> None:
        self._session = session
        self._rng = rng or random.Random()
        self._speed = max(0.1, speed)
        self._position = Point(0.0, 0.0)

    @property
    def position(self) -> Point:
        return self._position

    async def move_to(self, x: float, y: float) -> None:
        """Move the pointer along a human path to the target."""

        target = Point(float(x), float(y))
        for point in trajectory(self._position, target, self._rng):
            await self._mouse("mouseMoved", point.x, point.y)
            await asyncio.sleep(self._pause(0.012, 0.006))
        self._position = target

    async def click(self, x: float, y: float, *, button: str = "left") -> None:
        """Move to a point, press and release."""

        await self.move_to(x, y)
        await asyncio.sleep(hover_dwell(self._rng))
        pressed = {"button": button, "buttons": 1, "clickCount": 1}
        released = {"button": button, "buttons": 0, "clickCount": 1}
        await self._mouse("mousePressed", x, y, pressed)
        await asyncio.sleep(self._pause(0.07, 0.02))
        await self._mouse("mouseReleased", x, y, released)

    async def insert_text(self, text: str) -> None:
        """Insert text without key events, for input methods."""

        await self._session.send("Input.insertText", {"text": text})
        await asyncio.sleep(self._pause(0.05, 0.01))

    async def type_text(self, text: str, *, typo_rate: float = 0.0) -> None:
        """Type a string, optionally with a wrong character and correction."""

        if not 0.0 <= typo_rate <= 1.0:
            raise ValueError("typo_rate must be between 0 and 1")
        if not text.isascii():
            await self.insert_text(text)
            return
        for character in text:
            if typo_rate and character.isalpha() and self._rng.random() < typo_rate:
                wrong = chr((ord(character.lower()) - ord("a") + 1) % 26 + ord("a"))
                await self._type_stroke(strokes_for(wrong, self._rng, self._speed)[0])
                await self._backspace()
            await self._type_stroke(strokes_for(character, self._rng, self._speed)[0])
        await asyncio.sleep(self._rng.uniform(0.03, 0.10))

    async def _type_stroke(self, stroke: Keystroke) -> None:
        if stroke.shift:
            await self._shift(True)
        await self._key(stroke, down=True)
        await asyncio.sleep(stroke.hold)
        await self._key(stroke, down=False)
        if stroke.shift:
            await self._shift(False)
        await asyncio.sleep(stroke.pause)

    async def _backspace(self) -> None:
        await self._raw_key(_BACKSPACE, True, 0)
        await asyncio.sleep(self._pause(0.03, 0.01))
        await self._raw_key(_BACKSPACE, False, 0)
        await asyncio.sleep(self._pause(0.04, 0.01))

    async def read(self, *, minimum: float = 0.4, maximum: float = 1.6) -> None:
        """Idle for a reading-length pause, with no input events."""

        await asyncio.sleep(self._rng.uniform(minimum, max(minimum, maximum)))

    async def scroll(self, delta_y: float, *, x: float | None = None, y: float | None = None) -> None:
        """Scroll in several easing wheel events instead of one jump."""

        point = Point(x, y) if x is not None and y is not None else self._position
        segments = self._rng.randint(3, 8)
        weights = [self._rng.uniform(0.6, 1.4) for _ in range(segments)]
        total = sum(weights)
        for weight in weights:
            await self._mouse(
                "mouseWheel",
                point.x,
                point.y,
                {"deltaX": 0, "deltaY": delta_y * weight / total},
            )
            await asyncio.sleep(self._rng.uniform(0.008, 0.03))

    async def clear(self) -> None:
        """Select all and delete, so a fill replaces the current value."""

        await self._raw_key(_CONTROL, True, 2)
        await self._raw_key(_Key("a", "KeyA", 65), True, 2, text="a")
        await self._raw_key(_Key("a", "KeyA", 65), False, 2)
        await self._raw_key(_CONTROL, False, 0)
        await self._raw_key(_BACKSPACE, True, 0)
        await self._raw_key(_BACKSPACE, False, 0)
        await asyncio.sleep(self._pause(0.04, 0.01))

    async def _key(self, stroke: Keystroke, *, down: bool) -> None:
        key = _Key(stroke.key, stroke.code, stroke.key_code)
        await self._raw_key(
            key,
            down,
            _SHIFT_MODIFIER if stroke.shift else 0,
            text=stroke.text,
        )

    async def _raw_key(
        self,
        key: _Key,
        down: bool,
        modifiers: int = 0,
        *,
        text: str | None = None,
    ) -> None:
        payload = {
            "type": "keyDown" if down else "keyUp",
            "key": key.key,
            "code": key.code,
            "windowsVirtualKeyCode": key.key_code,
            "nativeVirtualKeyCode": key.key_code,
            "modifiers": modifiers,
            "timestamp": time.time(),
        }
        if down and text is not None:
            payload["text"] = text
            payload["unmodifiedText"] = text
        await self._session.send("Input.dispatchKeyEvent", payload)

    async def _shift(self, down: bool) -> None:
        payload = {
            "type": "keyDown" if down else "keyUp",
            "key": "Shift",
            "code": "ShiftLeft",
            "windowsVirtualKeyCode": 16,
            "nativeVirtualKeyCode": 16,
            "modifiers": _SHIFT_MODIFIER,
            "timestamp": time.time(),
        }
        await self._session.send("Input.dispatchKeyEvent", payload)
        await asyncio.sleep(self._pause(0.03, 0.01))

    async def _mouse(self, event_type: str, x: float, y: float, extra: dict | None = None) -> None:
        payload = {
            "type": event_type,
            "x": x,
            "y": y,
            "button": "none",
            "buttons": 0,
            "clickCount": 0,
            "timestamp": time.time(),
        }
        if extra:
            payload.update(extra)
        await self._session.send("Input.dispatchMouseEvent", payload)

    def _pause(self, seconds: float, jitter: float) -> float:
        return max(0.0, (seconds + self._rng.uniform(-jitter, jitter)) / self._speed)

    async def tab(self, count: int = 1) -> None:
        """Press Tab the given number of times, with a human pause."""

        for _ in range(max(0, count)):
            await self._raw_key(_TAB, True, 0)
            await asyncio.sleep(self._pause(0.03, 0.01))
            await self._raw_key(_TAB, False, 0)
            await asyncio.sleep(self._pause(0.04, 0.015))

    async def drag(
        self,
        start: tuple[float, float],
        end: tuple[float, float],
        *,
        button: str = "left",
    ) -> None:
        """Press, move along a path with the button held, then release."""

        await self.move_to(*start)
        await asyncio.sleep(hover_dwell(self._rng))
        pressed = {"button": button, "buttons": 1, "clickCount": 1}
        await self._mouse("mousePressed", start[0], start[1], pressed)
        for point in trajectory(Point(*start), Point(*end), self._rng):
            await self._mouse(
                "mouseMoved",
                point.x,
                point.y,
                {"button": button, "buttons": 1},
            )
            await asyncio.sleep(self._pause(0.012, 0.006))
        released = {"button": button, "buttons": 0, "clickCount": 1}
        await self._mouse("mouseReleased", end[0], end[1], released)
        self._position = Point(*end)
