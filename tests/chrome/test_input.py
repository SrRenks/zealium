"""Real-browser input: the event shapes the page actually receives."""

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

_LISTENERS = r"""
window.__events = [];
for (const type of ['keydown', 'keyup', 'mousedown', 'mouseup', 'wheel']) {
  window.addEventListener(type, (event) => {
    window.__events.push({
      type: event.type,
      key: event.key || null,
      code: event.code || null,
      x: event.clientX || 0,
      y: event.clientY || 0,
      deltaY: event.deltaY || 0,
    });
  }, true);
}
"""


def test_typing_and_clicking_events(tmp_path) -> None:
    async def scenario() -> None:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            browser = await engine.open(engine.profile("input"), headless=True)
            try:
                page = await browser.new_page()
                await page.goto("about:blank", wait="load")
                await page.evaluate(_LISTENERS)
                await page.human.type_text("abc 1")
                events = await page.evaluate("window.__events")
                keys = [event for event in events if event["type"] in ("keydown", "keyup")]
                assert [event["key"] for event in keys] == [
                    "a", "a", "b", "b", "c", "c", " ", " ", "1", "1"
                ]
                assert [event["code"] for event in keys if event["type"] == "keydown"] == [
                    "KeyA", "KeyB", "KeyC", "Space", "Digit1"
                ]

                await page.evaluate("window.__events = []")
                await page.human.click(40, 50)
                clicks = await page.evaluate("window.__events")
                pressed = [event for event in clicks if event["type"] == "mousedown"]
                released = [event for event in clicks if event["type"] == "mouseup"]
                assert len(pressed) == 1 and len(released) == 1
                assert abs(pressed[0]["x"] - 40) <= 1
                assert abs(pressed[0]["y"] - 50) <= 1

                await page.evaluate(
                    "document.body.style.height = '3000px'; window.__events = []"
                )
                await page.human.scroll(120, x=10, y=10)
                await asyncio.sleep(0.2)
                wheels = await page.evaluate("window.__events")
                assert abs(sum(event["deltaY"] for event in wheels if event["type"] == "wheel") - 120) < 0.5
            finally:
                await browser.close()

    asyncio.run(scenario())
