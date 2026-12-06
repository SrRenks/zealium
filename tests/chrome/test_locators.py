"""Locators and snapshot against a real page."""

from __future__ import annotations

import asyncio
import os
from urllib.parse import quote

import pytest

from zealium import Zealium
from zealium.errors import LocatorError

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]

HTML = """<!doctype html><html><body>
<label for="email">Email</label>
<input id="email" type="email">
<input id="name">
<button id="go" onclick="window.__clicked = true">Sign in</button>
<a href="#docs">Docs</a>
</body></html>"""


def test_role_text_and_fill(tmp_path) -> None:
    async def scenario() -> None:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            browser = await engine.open(engine.profile("locators"), headless=True)
            try:
                page = await browser.new_page()
                await page.goto("data:text/html," + quote(HTML), wait="load")

                snapshot = await page.snapshot()
                assert snapshot.find(role="button", name="Sign in")
                assert snapshot.find(text="Docs")

                await page.get_by_role("textbox", name="Email").fill("user@example.com")
                assert await page.evaluate("document.querySelector('#email').value") == "user@example.com"
                await page.locator("#name").fill("olá")
                assert await page.evaluate("document.querySelector('#name').value") == "olá"

                await page.get_by_role("button", name="Sign in").click()
                assert await page.evaluate("window.__clicked") is True

                await page.evaluate("window.__clicked = false")
                fallback = page.get_by_role("button", name="Missing").or_(page.locator("#go"))
                await fallback.click()
                assert await page.evaluate("window.__clicked") is True

                best = await page.find(role="button", name="Sign in", css="#go")
                assert best.strategy == "role"
                assert best.score == 1.0
                css_match = await page.find(css="#go")
                assert css_match.strategy == "css"
                assert css_match.score == 0.6
                text_match = await page.find(text="Docs")
                assert text_match.strategy == "text"
                with pytest.raises(LocatorError):
                    await page.find(role="button", name="Nothing")

                assert await page.locator("#email").count() == 1
                shot = tmp_path / "page.png"
                data = await page.screenshot(str(shot))
                assert data[:8] == b"\x89PNG\r\n\x1a\n"
                assert shot.read_bytes() == data
            finally:
                await browser.close()

    asyncio.run(scenario())
