"""Automation runs in an isolated world; the page main world stays separate."""

from __future__ import annotations

import asyncio
import os
from urllib.parse import quote

import pytest

from zealium import Zealium

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]

HTML = """<!doctype html><html><body>
<input id="email">
<button id="go" onclick="window.__clicked = true">Sign in</button>
</body></html>"""


def test_isolated_world_is_separate_from_main(tmp_path) -> None:
    async def scenario() -> None:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            browser = await engine.open(engine.profile("isolated"), headless=True)
            try:
                page = await browser.new_page()
                await page.goto("data:text/html," + quote(HTML), wait="load")
                await page.evaluate("window.__mainOnly = 42")
                assert await page.evaluate("window.__mainOnly") == 42
                assert await page.evaluate_isolated("typeof window.__mainOnly") == "undefined"
                assert await page.locator("#email").count() == 1
                await page.locator("#email").fill("user@example.com")
                assert await page.evaluate("document.querySelector('#email').value") == "user@example.com"
                await page.get_by_role("button", name="Sign in").click()
                assert await page.evaluate("window.__clicked") is True
            finally:
                await browser.close()

    asyncio.run(scenario())
