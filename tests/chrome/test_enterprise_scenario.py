"""The local enterprise scenario against a real Chrome."""

from __future__ import annotations

import asyncio
import os

import pytest

from zealium import Zealium
from zealium.diagnostics.enterprise import EnterpriseSite, run_enterprise

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]


def test_scenario_reports_clean_control_plane(tmp_path) -> None:
    async def scenario() -> None:
        site = await EnterpriseSite().start()
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                browser = await engine.open(engine.profile("scenario"), headless=True)
                try:
                    page = await browser.new_page()
                    await page.goto(site.url)
                    result = await run_enterprise(page)
                    by_name = {check["name"]: check for check in result["checks"]}
                    assert by_name["webdriver"]["ok"] is True
                    assert by_name["chrome_object"]["ok"] is True
                    assert by_name["automation_globals"]["ok"] is True
                    assert by_name["webrtc_candidates"]["ok"] is True
                    assert result["total"] == 14
                    assert "pointer" in by_name and "taskbar" in by_name
                    assert result["screen"] == [1366, 768]
                    assert result["window"][0] == 1360
                    assert by_name["taskbar"]["ok"] is True
                    assert result["score"] >= 0.75
                    assert "HeadlessChrome" not in await page.evaluate("navigator.userAgent")
                    entropy = await page.evaluate(
                        "navigator.userAgentData.getHighEntropyValues(['fullVersionList'])"
                    )
                    assert entropy["fullVersionList"]
                    brands = await page.evaluate(
                        "navigator.userAgentData.brands.map((entry) => entry.brand)"
                    )
                    if browser.branded:
                        assert "Google Chrome" in brands
                    else:
                        assert "Google Chrome" not in brands
                finally:
                    await browser.close()
        finally:
            await site.close()

    asyncio.run(scenario())
