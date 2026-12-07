"""Frames and file uploads."""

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
<iframe name="inner" srcdoc="<p id='inside'>nested</p>"></iframe>
<input id="upload" type="file">
</body></html>"""


def test_frames_and_uploads(tmp_path) -> None:
    async def scenario() -> None:
        upload = tmp_path / "hello.txt"
        upload.write_text("payload", encoding="utf-8")
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            browser = await engine.open(engine.profile("breadth"), headless=True)
            try:
                page = await browser.new_page()
                await page.goto("data:text/html," + quote(HTML), wait="load")
                frames = await page.frames()
                inner = [frame for frame in frames if frame.name == "inner"]
                assert inner, [frame.name for frame in frames]
                assert await inner[0].evaluate_isolated(
                    "document.querySelector('#inside').textContent"
                ) == "nested"
                await page.evaluate(
                    "document.querySelector('iframe').srcdoc = \"<p id='inside'>changed</p>\""
                )
                await asyncio.sleep(0.3)
                assert await inner[0].evaluate_isolated(
                    "document.querySelector('#inside').textContent"
                ) == "changed"
                assert await page.evaluate("alert('x'); 2") == 2
                await page.locator("#upload").set_input_files(upload)
                assert await page.evaluate(
                    "document.querySelector('#upload').files[0].name"
                ) == "hello.txt"
            finally:
                await browser.close()

    asyncio.run(scenario())
