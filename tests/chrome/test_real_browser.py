"""Real-browser smoke test, opt-in through ZEALIUM_CHROME."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest

from zealium import Zealium

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]


def test_real_chrome_headless(tmp_path) -> None:
    async def scenario() -> None:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            profile = engine.profile("smoke")
            browser = await engine.open(profile, headless=True)
            try:
                assert browser.host is not None
                assert browser.identity is not None
                page = await browser.new_page("data:text/html,<title>smoke</title><h1>ok</h1>")
                assert await page.title() == "smoke"
                assert "ok" in await page.content()
                assert browser.pid is not None
                cmdline = Path(f"/proc/{browser.pid}/cmdline").read_bytes().decode(errors="replace")
                assert "--remote-debugging-pipe" in cmdline
                assert "--remote-debugging-port" not in cmdline
                assert _listening_sockets(browser.pid) == set()
            finally:
                await browser.close()

    asyncio.run(scenario())


def _listening_sockets(pid: int) -> set[str]:
    """Return the listening TCP inodes owned by the process, if /proc exists."""

    inodes: set[str] = set()
    try:
        descriptors = list(Path(f"/proc/{pid}/fd").iterdir())
    except OSError:
        return set()
    for descriptor in descriptors:
        try:
            target = os.readlink(descriptor)
        except OSError:
            continue
        if target.startswith("socket:["):
            inodes.add(target[8:-1])
    listening: set[str] = set()
    for table in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            lines = Path(table).read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines[1:]:
            fields = line.split()
            if len(fields) > 9 and fields[3] == "0A" and fields[9] in inodes:
                listening.add(fields[1])
    return listening
