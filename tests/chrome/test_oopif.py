"""A cross-site iframe is tracked as an OOPIF session."""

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

_OUTER = b"""<!doctype html><html><body>
<iframe name="inner" src="http://localhost:__PORT__/"></iframe>
</body></html>"""
_INNER = b"""<!doctype html><html><body>
<p id="inside">oopif</p>
<button id="b" onclick="document.querySelector('#inside').textContent='clicked'">press</button>
</body></html>"""


async def _serve(body: bytes, host: str) -> tuple[asyncio.AbstractServer, int]:
    async def handler(reader, writer):
        try:
            await reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            writer.close()
            return
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: "
            + str(len(body)).encode()
            + b"\r\nConnection: close\r\n\r\n"
            + body
        )
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handler, host, 0)
    return server, int(server.sockets[0].getsockname()[1])


def test_cross_site_iframe_is_an_oopif(tmp_path) -> None:
    async def scenario() -> None:
        inner_server, inner_port = await _serve(_INNER, "localhost")
        outer_body = _OUTER.replace(b"__PORT__", str(inner_port).encode())
        outer_server, outer_port = await _serve(outer_body, "127.0.0.1")
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                browser = await engine.open(engine.profile("oopif"), headless=True)
                try:
                    page = await browser.new_page()
                    await page.goto(f"http://127.0.0.1:{outer_port}/")
                    await asyncio.sleep(0.5)
                    frames = await page.frames()
                    inner = [frame for frame in frames if frame.name == "inner"]
                    assert inner, [(frame.name, frame.url) for frame in frames]
                    assert inner[0].session is not None
                    assert await inner[0].evaluate_isolated(
                        "document.querySelector('#inside').textContent"
                    ) == "oopif"
                    assert await inner[0].locator("#inside").text_content() == "oopif"
                    await inner[0].locator("#b").click()
                    assert await inner[0].evaluate_isolated(
                        "document.querySelector('#inside').textContent"
                    ) == "clicked"
                finally:
                    await browser.close()
        finally:
            inner_server.close()
            outer_server.close()

    asyncio.run(scenario())
