"""The fingerprint coherence corpus against a real Chrome."""

from __future__ import annotations

import asyncio
import os

import pytest

from zealium import Zealium
from zealium.diagnostics.coherence import CoherenceSite, run_coherence

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]


def test_coherence_corpus_runs(tmp_path) -> None:
    async def scenario() -> None:
        site = await CoherenceSite().start()
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                browser = await engine.open(engine.profile("coherence"), headless=True)
                try:
                    page = await browser.new_page()
                    await page.goto(site.url)
                    result = await run_coherence(page)
                    by_name = {check["name"]: check for check in result["checks"]}
                    assert by_name["canvas_stable"]["ok"] is True
                    assert by_name["fonts_present"]["ok"] is True
                    assert by_name["codec_support"]["ok"] is True
                    assert by_name["world_consistency"]["ok"] is True
                    assert result["total"] == 15
                finally:
                    await browser.close()
        finally:
            await site.close()

    asyncio.run(scenario())
