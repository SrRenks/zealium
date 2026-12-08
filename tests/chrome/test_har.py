"""The HAR recorder captures one loopback request."""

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

_PAGE = b"<!doctype html><html><body><p id='har'>recorded</p></body></html>"


def test_har_records_a_request(tmp_path) -> None:
    async def scenario() -> tuple[str, dict]:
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
                browser = await engine.open(engine.profile("har"), headless=True)
                try:
                    page = await browser.new_page()
                    await page.start_har()
                    url = f"http://127.0.0.1:{port}/"
                    await page.goto(url)
                    return url, await page.stop_har()
                finally:
                    await browser.close()
        finally:
            server.close()

    url, document = asyncio.run(scenario())
    assert document["log"]["version"] == "1.2"
    entries = document["log"]["entries"]
    assert entries
    entry = next(item for item in entries if item["request"]["url"] == url)
    assert entry["request"]["method"] == "GET"
    assert entry["response"]["status"] == 200
    assert "text/html" in entry["response"]["content"]["mimeType"]
    assert isinstance(entry["request"]["headers"], list)
    assert any(header["name"].lower() == "user-agent" for header in entry["request"]["headers"])
    assert entry["time"] >= 0
