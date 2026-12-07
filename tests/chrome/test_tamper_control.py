"""A main-world patch is caught by the cross-world check."""

from __future__ import annotations

import asyncio
import os

import pytest

from zealium import Zealium
from zealium.diagnostics.coherence import CoherenceSite, run_coherence
from zealium.stealth import Injector, Patch

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]


def test_main_world_patch_breaks_consistency(tmp_path) -> None:
    async def scenario() -> None:
        site = await CoherenceSite().start()
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                browser = await engine.open(engine.profile("tamper"), headless=True)
                browser.injector = Injector(
                    [Patch("tamper", "window.__zealiumTamper = 1;")]
                )
                try:
                    page = await browser.new_page()
                    await page.goto(site.url)
                    result = await run_coherence(page)
                    by_name = {check["name"]: check for check in result["checks"]}
                    assert by_name["world_consistency"]["ok"] is False
                finally:
                    await browser.close()
        finally:
            await site.close()

    asyncio.run(scenario())
