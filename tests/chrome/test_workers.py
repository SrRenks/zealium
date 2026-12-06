"""Worker auto-attach and injection against a real Chrome."""

from __future__ import annotations

import asyncio
import os

import pytest

from zealium import Zealium
from zealium.stealth import Injector, Patch

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]

_PAGE = b"""<!doctype html><html><body><h1>worker</h1>
<script>
const source = "self.marker = 'worker';";
window.__worker = new Worker(URL.createObjectURL(new Blob([source], {type: 'text/javascript'})));
</script>
</body></html>"""


async def _serve() -> tuple[asyncio.AbstractServer, str]:
    async def handler(reader, writer):
        try:
            await reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            writer.close()
            return
        head = (
            b"HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\n"
            b"Content-Length: " + str(len(_PAGE)).encode() + b"\r\nConnection: close\r\n\r\n"
        )
        writer.write(head + _PAGE)
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    port = int(server.sockets[0].getsockname()[1])
    return server, f"http://127.0.0.1:{port}/"


def test_worker_receives_the_registered_patch(tmp_path) -> None:
    async def scenario() -> None:
        server, url = await _serve()
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                browser = await engine.open(engine.profile("workers"), headless=True)
                browser.injector = Injector(
                    [Patch("synthetic", "self.__zealiumWorker = 'ok';")]
                )
                try:
                    page = await browser.new_page()
                    await page.goto(url, wait="load")
                    for _ in range(50):
                        if browser.workers:
                            break
                        await asyncio.sleep(0.1)
                    assert browser.workers, "no worker session was attached"
                    session = browser.workers[0]
                    value = None
                    for _ in range(50):
                        result = await session.send(
                            "Runtime.evaluate",
                            {"expression": "self.__zealiumWorker", "returnByValue": True},
                        )
                        value = result.get("result", {}).get("value")
                        if value == "ok":
                            break
                        await asyncio.sleep(0.1)
                    assert value == "ok"
                finally:
                    await browser.close()
        finally:
            server.close()

    asyncio.run(scenario())
