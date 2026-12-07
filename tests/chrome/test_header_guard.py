"""Chrome requests carry no injected proxy or engine headers."""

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

_PAGE = b"<!doctype html><html><body>headers</body></html>"


def test_request_headers_stay_clean(tmp_path) -> None:
    captured: dict[str, bytes] = {}

    async def handler(reader, writer):
        try:
            head = await reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            writer.close()
            return
        captured["head"] = head
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: "
            + str(len(_PAGE)).encode()
            + b"\r\nConnection: close\r\n\r\n"
            + _PAGE
        )
        await writer.drain()
        writer.close()

    async def scenario() -> None:
        server = await asyncio.start_server(handler, "127.0.0.1", 0)
        port = int(server.sockets[0].getsockname()[1])
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                browser = await engine.open(engine.profile("headers"), headless=True)
                try:
                    page = await browser.new_page()
                    await page.goto(f"http://127.0.0.1:{port}/")
                finally:
                    await browser.close()
        finally:
            server.close()

    asyncio.run(scenario())
    head = captured["head"].decode("latin-1").lower()
    assert "\r\nuser-agent: " in head
    for injected in ("x-zealium", "proxy-connection", "x-forwarded-for"):
        assert injected not in head
