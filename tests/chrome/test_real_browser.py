"""Real-browser smoke test, opt-in through ZEALIUM_CHROME."""

from __future__ import annotations

import asyncio
import os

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
            finally:
                await browser.close()

    asyncio.run(scenario())
