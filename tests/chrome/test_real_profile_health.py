"""A graceful close flushes cookies and records the close type."""

from __future__ import annotations

import asyncio
import os

import pytest

from zealium import Zealium
from zealium.diagnostics.profile import profile_health

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]

_PAGE = b"<!doctype html><html><body>health</body></html>"


async def _serve() -> tuple[asyncio.AbstractServer, str]:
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
    return server, f"http://127.0.0.1:{port}/"


def test_graceful_close_persists_cookies(tmp_path) -> None:
    async def scenario() -> None:
        server, url = await _serve()
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                profile = engine.profile("health")
                browser = await engine.open(profile, headless=True)
                page = await browser.new_page()
                await page.goto(url)
                await page.evaluate("document.cookie = 'a=1; max-age=3600; path=/'")
                await browser.close()
                report = profile_health(profile)
                assert report["cookies"]["total"] >= 1
                assert report["meta"].get("last_close") == "graceful"
        finally:
            server.close()

    asyncio.run(scenario())
