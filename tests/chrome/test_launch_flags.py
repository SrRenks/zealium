"""The launch line stays free of known automation tells."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import pytest

from zealium import Zealium

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
    pytest.mark.skipif(not sys.platform.startswith("linux"), reason="procfs is Linux only"),
]

BANNED = (
    "--enable-automation",
    "--disable-component-update",
    "--disable-extensions",
    "--disable-default-apps",
    "--disable-popup-blocking",
    "--disable-background-networking",
)


def test_launch_flags_are_clean(tmp_path) -> None:
    async def scenario() -> None:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            browser = await engine.open(engine.profile("flags"), headless=True)
            try:
                pid = browser.pid
                raw = Path(f"/proc/{pid}/cmdline").read_bytes()
                command = raw.replace(b"\0", b" ").decode("utf-8", "replace")
                assert "--remote-debugging-pipe" in command
                assert "--remote-debugging-port" not in command
                for banned in BANNED:
                    assert banned not in command, banned
            finally:
                await browser.close()

    asyncio.run(scenario())
