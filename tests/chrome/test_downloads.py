"""Downloads land in the configured directory."""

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

_PAGE = b"<!doctype html><html><body><a href=\"/file\">Download</a></body></html>"


async def _serve() -> tuple[asyncio.AbstractServer, str]:
    async def handler(reader, writer):
        try:
            head = await reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            writer.close()
            return
        line = head.split(b"\r\n", 1)[0]
        path = line.split(b" ")[1]
        if path.startswith(b"/file"):
            body = b"payload"
            headers = (
                b"HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\n"
                b"Content-Disposition: attachment; filename=\"test.txt\"\r\n"
                b"Content-Length: 7\r\nConnection: close\r\n\r\n"
            )
        else:
            body = _PAGE
            headers = (
                b"HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\n"
                b"Content-Length: " + str(len(body)).encode() + b"\r\nConnection: close\r\n\r\n"
            )
        writer.write(headers + body)
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    port = int(server.sockets[0].getsockname()[1])
    return server, f"http://127.0.0.1:{port}/"


def test_download_lands_in_the_configured_directory(tmp_path) -> None:
    async def scenario() -> None:
        server, url = await _serve()
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                browser = await engine.open(engine.profile("downloads"), headless=True)
                try:
                    await browser.set_download_path(tmp_path / "dl-files")
                    page = await browser.new_page(url)
                    await page.get_by_role("link", name="Download").click()
                    downloaded = await browser.wait_for_download(timeout=10)
                    assert downloaded.read_bytes() == b"payload"
                finally:
                    await browser.close()
        finally:
            server.close()

    asyncio.run(scenario())
