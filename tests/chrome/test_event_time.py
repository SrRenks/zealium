"""Trusted pointer and key events reach the page."""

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

_PAGE = b"""<!doctype html><html><body>
<button id="b">press</button>
<script>
window.__events = [];
for (const type of ['mousemove', 'mousedown', 'mouseup', 'keydown', 'keyup']) {
  window.addEventListener(type, (event) => {
    window.__events.push({type, ts: event.timeStamp, trusted: event.isTrusted});
  }, true);
}
</script>
</body></html>"""


def test_trusted_events_have_timestamps(tmp_path) -> None:
    events: list[dict] = []

    async def scenario() -> None:
        async def handler(reader, writer):
            try:
                await reader.readuntil(b"\r\n\r\n")
            except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
                writer.close()
                return
            writer.write(
                b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: "
                + str(len(_PAGE)).encode()
                + b"\r\nConnection: close\r\n\r\n"
                + _PAGE
            )
            await writer.drain()
            writer.close()

        server = await asyncio.start_server(handler, "127.0.0.1", 0)
        port = int(server.sockets[0].getsockname()[1])
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                browser = await engine.open(engine.profile("events"), headless=True)
                try:
                    page = await browser.new_page()
                    await page.goto(f"http://127.0.0.1:{port}/")
                    await page.human.click(40.0, 40.0)
                    await page.human.type_text("a")
                    events.extend(await page.evaluate("window.__events"))
                finally:
                    await browser.close()
        finally:
            server.close()

    asyncio.run(scenario())
    assert any(event["type"] == "mousedown" and event["trusted"] for event in events)
    assert any(event["type"] == "keydown" and event["trusted"] for event in events)
    assert all(event["ts"] > 0 for event in events if event["trusted"])
