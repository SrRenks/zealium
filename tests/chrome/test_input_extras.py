"""Tab focuses the next control; drag presses, moves and releases."""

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

_FORM = b"""<!doctype html><html><body>
<input id="a"><input id="b">
<div id="pad" style="width:200px;height:120px">pad</div>
<script>
window.__events = { down: 0, move: 0, up: 0 };
const pad = document.querySelector('#pad');
pad.addEventListener('mousedown', () => window.__events.down++);
pad.addEventListener('mousemove', () => { if (window.__events.down) window.__events.move++; });
pad.addEventListener('mouseup', () => window.__events.up++);
</script>
</body></html>"""


def test_tab_and_drag(tmp_path) -> None:
    async def scenario() -> None:
        async def handler(reader, writer):
            try:
                await reader.readuntil(b"\r\n\r\n")
            except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
                writer.close()
                return
            writer.write(
                b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: "
                + str(len(_FORM)).encode()
                + b"\r\nConnection: close\r\n\r\n"
                + _FORM
            )
            await writer.drain()
            writer.close()

        server = await asyncio.start_server(handler, "127.0.0.1", 0)
        port = int(server.sockets[0].getsockname()[1])
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                browser = await engine.open(engine.profile("input"), headless=True)
                try:
                    page = await browser.new_page()
                    await page.goto(f"http://127.0.0.1:{port}/")
                    await page.human.tab()
                    assert await page.evaluate("document.activeElement.id") == "a"
                    await page.human.tab()
                    assert await page.evaluate("document.activeElement.id") == "b"
                    await page.human.drag((30.0, 90.0), (150.0, 110.0))
                    events = await page.evaluate("window.__events")
                    assert events["down"] == 1
                    assert events["move"] >= 1
                    assert events["up"] == 1
                finally:
                    await browser.close()
        finally:
            server.close()

    asyncio.run(scenario())
