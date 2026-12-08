"""The form helper fills fields in order and submits."""

from __future__ import annotations

import asyncio
import os

import pytest

from zealium import Zealium
from zealium.forms import fill_form

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]

_PAGE = b"""<!doctype html><html><body>
<form id="f"><input id="a"><input id="b">
<button id="go" type="button" onclick="window.__sent = true">send</button></form>
</body></html>"""


def test_fill_form_focus_and_submit(tmp_path) -> None:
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
                browser = await engine.open(engine.profile("form"), headless=True)
                try:
                    page = await browser.new_page()
                    await page.goto(f"http://127.0.0.1:{port}/")
                    await fill_form(
                        page,
                        [("#a", "first"), ("#b", "second")],
                        submit="#go",
                    )
                    assert await page.evaluate("window.__sent === true") is True
                    assert await page.evaluate("document.querySelector('#a').value") == "first"
                    assert await page.evaluate("document.querySelector('#b').value") == "second"
                finally:
                    await browser.close()
        finally:
            server.close()

    asyncio.run(scenario())
