"""X11 input through the XTest extension.

The backend is optional and explicit. It exists for targets that inspect input
provenance, and it needs a real X display: there is no headless path. Screen
coordinates are derived from the page's own window metrics, so callers keep
working in page coordinates.
"""

from __future__ import annotations

import asyncio
import ctypes
import ctypes.util
import json
import random

from ..errors import Unsupported
from .trajectory import Point, trajectory
from .typing import strokes_for

_KEYSYMS = {
    " ": "space",
    ".": "period",
    ",": "comma",
    "-": "minus",
    "'": "apostrophe",
    ";": "semicolon",
    "/": "slash",
}
def keysym_name(character: str) -> tuple[str, bool]:
    """Map a character to its X11 keysym name and shift state."""

    if character.isascii() and character.isalpha():
        return character.lower(), character.isupper()
    if character.isascii() and character.isdigit():
        return character, False
    shifted = {
        "_": "-",
        ":": ";",
        "?": "/",
        "!": "1",
        "@": "2",
    }
    if character in shifted:
        return shifted[character], True
    if character in _KEYSYMS:
        return _KEYSYMS[character], False
    raise ValueError(f"character {character!r} has no X11 keysym mapping")


def _load(name: str):
    path = ctypes.util.find_library(name)
    if not path:
        return None
    try:
        return ctypes.CDLL(path)
    except OSError:
        return None


def x11_available() -> bool:
    """True when an X display can be opened."""

    xlib = _load("X11")
    if xlib is None:
        return False
    xlib.XOpenDisplay.argtypes = [ctypes.c_char_p]
    xlib.XOpenDisplay.restype = ctypes.c_void_p
    xlib.XCloseDisplay.argtypes = [ctypes.c_void_p]
    display = xlib.XOpenDisplay(None)
    if not display:
        return False
    xlib.XCloseDisplay(ctypes.c_void_p(display))
    return True


class X11Input:
    """Pointer and keyboard input through XTest."""

    def __init__(
        self,
        session,
        *,
        rng: random.Random | None = None,
        speed: float = 1.0,
    ) -> None:
        self._xlib = _load("X11")
        self._xtst = _load("Xtst")
        if self._xlib is None or self._xtst is None:
            raise Unsupported("XTest is not available on this system")
        self._bind_signatures()
        self._xlib.XOpenDisplay.argtypes = [ctypes.c_char_p]
        self._xlib.XOpenDisplay.restype = ctypes.c_void_p
        self._display = self._xlib.XOpenDisplay(None)
        if not self._display:
            raise Unsupported("X11 display is not available")
        self._display = ctypes.c_void_p(self._display)
        self._session = session
        self._rng = rng or random.Random()
        self._speed = max(0.1, speed)
        self._shift_code = self._keycode("Shift_L")
        self._origin = Point(0.0, 0.0)

    def close(self) -> None:
        if self._display is not None:
            self._xlib.XCloseDisplay(self._display)
            self._display = None

    async def origin(self) -> Point:
        """Content origin in screen coordinates, from the page's own metrics."""

        expression = (
            "JSON.stringify({x: window.screenX, y: window.screenY, "
            "ow: window.outerWidth, iw: window.innerWidth, "
            "oh: window.outerHeight, ih: window.innerHeight})"
        )
        result = await self._session.send(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True},
        )
        payload = json.loads(result["result"]["value"])
        border = max(0.0, (payload["ow"] - payload["iw"]) / 2)
        chrome_ui = max(0.0, payload["oh"] - payload["ih"])
        self._origin = Point(payload["x"] + border, payload["y"] + chrome_ui)
        return self._origin

    async def move_to(self, x: float, y: float) -> None:
        origin = await self.origin()
        target = Point(origin.x + x, origin.y + y)
        start = Point(origin.x, origin.y)
        for point in trajectory(start, target, self._rng):
            self._motion(point.x, point.y)
            await asyncio.sleep(self._pause(0.012, 0.006))

    async def click(self, x: float, y: float, *, button: int = 1) -> None:
        await self.move_to(x, y)
        self._button(button, True)
        await asyncio.sleep(self._pause(0.07, 0.02))
        self._button(button, False)

    async def type_text(self, text: str) -> None:
        for stroke in strokes_for(text, self._rng, self._speed):
            keycode = self._keycode(_x11_key_name(stroke))
            if stroke.shift:
                self._key(self._shift_code, True)
            self._key(keycode, True)
            await asyncio.sleep(stroke.hold)
            self._key(keycode, False)
            if stroke.shift:
                self._key(self._shift_code, False)
            await asyncio.sleep(stroke.pause)

    async def scroll(self, delta_y: float) -> None:
        button = 5 if delta_y > 0 else 4
        steps = max(1, min(8, int(abs(delta_y) // 100) or 1))
        for _ in range(steps):
            self._button(button, True)
            self._button(button, False)
            await asyncio.sleep(self._pause(0.03, 0.01))

    def _bind_signatures(self) -> None:
        self._xlib.XFlush.argtypes = [ctypes.c_void_p]
        self._xlib.XCloseDisplay.argtypes = [ctypes.c_void_p]
        self._xlib.XStringToKeysym.argtypes = [ctypes.c_char_p]
        self._xlib.XStringToKeysym.restype = ctypes.c_ulong
        self._xlib.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        self._xlib.XKeysymToKeycode.restype = ctypes.c_ubyte
        self._xtst.XTestFakeMotionEvent.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong
        ]
        self._xtst.XTestFakeButtonEvent.argtypes = [
            ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong
        ]
        self._xtst.XTestFakeKeyEvent.argtypes = [
            ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong
        ]

    def _keycode(self, name: str) -> int:
        keysym = self._xlib.XStringToKeysym(name.encode("ascii"))
        if not keysym:
            raise Unsupported(f"X11 has no keysym named {name!r}")
        return int(self._xlib.XKeysymToKeycode(self._display, keysym))

    def _motion(self, x: float, y: float) -> None:
        self._xtst.XTestFakeMotionEvent(self._display, -1, int(x), int(y), 0)
        self._xlib.XFlush(self._display)

    def _button(self, button: int, down: bool) -> None:
        self._xtst.XTestFakeButtonEvent(self._display, button, int(down), 0)
        self._xlib.XFlush(self._display)

    def _key(self, keycode: int, down: bool) -> None:
        self._xtst.XTestFakeKeyEvent(self._display, keycode, int(down), 0)
        self._xlib.XFlush(self._display)

    def _pause(self, seconds: float, jitter: float) -> float:
        return max(0.0, (seconds + self._rng.uniform(-jitter, jitter)) / self._speed)


def _x11_key_name(stroke) -> str:
    key = stroke.key
    if len(key) == 1 and key.isalpha():
        return key.lower()
    return _KEYSYMS.get(key, key)
