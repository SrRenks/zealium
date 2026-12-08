"""A .test host loads through the proxy relay, proving remote DNS."""

from __future__ import annotations

import asyncio
import os

import pytest

from zealium import Identity, Zealium
from zealium.network.relay import ProxyRelay
from zealium.types import ProxySpec

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]

_PAGE = b"<!doctype html><html><body><p id='dns'>via proxy</p></body></html>"
_HOST = "dns-proof.zealium.test"


def test_dot_test_host_is_resolved_by_the_proxy(tmp_path) -> None:
    seen: list[str] = []

    async def upstream(reader, writer):
        try:
            head = await reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            writer.close()
            return
        request = head.split(b"\r\n", 1)[0].decode("latin-1")
        seen.append(request)
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: "
            + str(len(_PAGE)).encode()
            + b"\r\nConnection: close\r\n\r\n"
            + _PAGE
        )
        await writer.drain()
        writer.close()

    async def scenario() -> None:
        proxy = await asyncio.start_server(upstream, "127.0.0.1", 0)
        proxy_port = int(proxy.sockets[0].getsockname()[1])
        relay = await ProxyRelay(
            ProxySpec(url=f"http://127.0.0.1:{proxy_port}")
        ).start()
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                profile = engine.profile(
                    "dns", identity=Identity(proxy=relay.url)
                )
                browser = await engine.open(profile, headless=True)
                try:
                    page = await browser.new_page()
                    await page.goto(f"http://{_HOST}/")
                    assert await page.evaluate("document.querySelector('#dns').textContent") == "via proxy"
                finally:
                    await browser.close()
        finally:
            await relay.close()
            proxy.close()

    asyncio.run(scenario())
    assert any(_HOST in request for request in seen), seen
