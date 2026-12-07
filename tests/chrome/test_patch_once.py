"""A registered patch is applied once to a top page."""

from __future__ import annotations

import asyncio
import os

import pytest

from zealium import Zealium
from zealium.stealth import Injector, Patch

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]


def test_top_page_receives_one_patch(tmp_path) -> None:
    async def scenario() -> None:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            browser = await engine.open(engine.profile("patch"), headless=True)
            browser.injector = Injector(
                [Patch("counter", "window.__patchCount = (window.__patchCount || 0) + 1;")]
            )
            try:
                page = await browser.new_page()
                await page.goto("data:text/html,<p>patch</p>")
                assert await page.evaluate("window.__patchCount") == 1
            finally:
                await browser.close()

    asyncio.run(scenario())
