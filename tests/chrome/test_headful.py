"""Headful launch smoke for a virtual or real display."""

from __future__ import annotations

import asyncio
import os

import pytest

from zealium import Zealium

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
    pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="no X display"),
]


def test_headful_page_renders(tmp_path) -> None:
    async def scenario() -> None:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            browser = await engine.open(engine.profile("headful"), headless=False)
            try:
                page = await browser.new_page()
                await page.goto("data:text/html,<h1>headful</h1>")
                assert await page.evaluate("document.querySelector('h1').textContent") == "headful"
                assert await page.evaluate("window.innerWidth") > 0
                png = await page.screenshot()
                assert png[:8] == b"\x89PNG\r\n\x1a\n"
                assert "HeadlessChrome" not in await page.evaluate("navigator.userAgent")
            finally:
                await browser.close()

    asyncio.run(scenario())
