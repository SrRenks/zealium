"""Service workers inherit the browser-wide headless user agent."""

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

_PAGE = b"""<!doctype html><script>
navigator.serviceWorker.register('/sw.js');
</script>"""
_SW = b"self.onmessage = (event) => event.ports[0].postMessage(navigator.userAgent);"

_UA_EXPRESSION = """(async () => {
  const registration = await navigator.serviceWorker.getRegistration();
  if (!registration || !registration.active) return null;
  const channel = new MessageChannel();
  const answer = new Promise((resolve) => { channel.port1.onmessage = (event) => resolve(event.data); });
  registration.active.postMessage('ua', [channel.port2]);
  return answer;
})()"""


async def _serve() -> tuple[asyncio.AbstractServer, str]:
    async def handler(reader, writer):
        try:
            head = await reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            writer.close()
            return
        path = head.split(b"\r\n", 1)[0].split(b" ")[1]
        body = _SW if path.startswith(b"/sw.js") else _PAGE
        kind = b"text/javascript" if path.startswith(b"/sw.js") else b"text/html"
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: " + kind
            + b"\r\nContent-Length: " + str(len(body)).encode()
            + b"\r\nConnection: close\r\n\r\n" + body
        )
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    port = int(server.sockets[0].getsockname()[1])
    return server, f"http://127.0.0.1:{port}/"


def test_service_worker_uses_the_page_user_agent(tmp_path) -> None:
    async def scenario() -> None:
        server, url = await _serve()
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                browser = await engine.open(engine.profile("sw"), headless=True)
                try:
                    page = await browser.new_page()
                    await page.goto(url)
                    await asyncio.sleep(1.0)
                    agent = await page.evaluate(_UA_EXPRESSION)
                    assert isinstance(agent, str) and agent
                    assert "HeadlessChrome" not in agent
                finally:
                    await browser.close()
        finally:
            server.close()

    asyncio.run(scenario())
