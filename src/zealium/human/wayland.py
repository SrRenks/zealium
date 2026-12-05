"""Wayland input through ydotool.

This backend is best effort: ydotool needs its daemon and a working uinput
device, and its CLI differs between releases. The engine refuses the backend
when the environment cannot support it instead of failing mid-task.
"""

from __future__ import annotations

import asyncio
import os
import shutil
import subprocess

from ..errors import Unsupported


def ydotool_available() -> bool:
    """True when a Wayland session and the ydotool binary are present."""

    return bool(os.environ.get("WAYLAND_DISPLAY")) and shutil.which("ydotool") is not None


class WaylandInput:
    """Pointer and keyboard input through the ydotool CLI."""

    def __init__(self, session, *, speed: float = 1.0) -> None:
        if not ydotool_available():
            raise Unsupported(
                "Wayland input needs WAYLAND_DISPLAY and the ydotool binary",
            )
        self._session = session
        self._speed = max(0.1, speed)

    async def type_text(self, text: str) -> None:
        await asyncio.to_thread(self._run, "type", text)

    async def click(self, x: float, y: float) -> None:
        await asyncio.to_thread(self._run, "mousemove", "--absolute", str(int(x)), str(int(y)))
        await asyncio.to_thread(self._run, "click", "0xC0")

    async def scroll(self, delta_y: float) -> None:
        await asyncio.to_thread(self._run, "scroll", str(int(delta_y)))

    def _run(self, *arguments: str) -> None:
        subprocess.run(["ydotool", *arguments], check=True, timeout=15)
