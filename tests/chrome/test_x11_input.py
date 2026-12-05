"""X11 input against a real Chrome window. Opt-in: it moves the real pointer."""

from __future__ import annotations

import asyncio
import os

import pytest

from zealium import Zealium

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")
ENABLED = os.environ.get("ZEALIUM_X11_TEST") == "1" and bool(os.environ.get("DISPLAY"))

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.x11,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
    pytest.mark.skipif(not ENABLED, reason="set ZEALIUM_X11_TEST=1 on a live X11 display"),
]

_LISTENERS = r"""
window.__events = [];
for (const type of ['mousedown', 'mouseup', 'keydown', 'keyup']) {
  window.addEventListener(type, (event) => {
    window.__events.push({
      type: event.type,
      key: event.key || null,
      x: event.clientX || 0,
      y: event.clientY || 0,
    });
  }, true);
}
"""


def test_x11_click_and_key(tmp_path) -> None:
    async def scenario() -> None:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            browser = await engine.open(engine.profile("x11"), headless=False, input="x11")
            try:
                page = await browser.new_page()
                await page.goto("about:blank", wait="load")
                await page.evaluate(_LISTENERS)
                await page._session.send("Page.bringToFront")
                await page.human.click(200, 200)
                await page.human.type_text("x")
                await asyncio.sleep(0.3)
                events = await page.evaluate("window.__events")
            finally:
                await browser.close()
        pressed = [event for event in events if event["type"] == "mousedown"]
        keys = [event for event in events if event["type"] == "keydown"]
        assert len(pressed) == 1
        assert abs(pressed[0]["x"] - 200) <= 2
        assert abs(pressed[0]["y"] - 200) <= 2
        assert [event["key"] for event in keys] == ["x"]

    asyncio.run(scenario())
