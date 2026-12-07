"""Warm-up visits loopback pages and records the storage it produced."""

from __future__ import annotations

import asyncio
import os

import pytest

from zealium import Zealium
from zealium.warmup import WarmupPlan, WarmupSite, run_warmup

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]

_PAGE = b"<!doctype html><html><body><p>warm</p></body></html>"


async def _serve() -> tuple[asyncio.AbstractServer, str]:
    async def handler(reader, writer):
        try:
            request = await reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            writer.close()
            return
        name = b"a" if b"GET /b" in request else b"b"
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nSet-Cookie: "
            + name
            + b"=1; Path=/\r\nContent-Length: "
            + str(len(_PAGE)).encode()
            + b"\r\nConnection: close\r\n\r\n"
            + _PAGE
        )
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    return server, f"http://127.0.0.1:{int(server.sockets[0].getsockname()[1])}"


def test_warmup_records_storage(tmp_path) -> None:
    async def scenario() -> None:
        server, origin = await _serve()
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                browser = await engine.open(engine.profile("warm"), headless=True)
                try:
                    page = await browser.new_page()
                    plan = WarmupPlan(
                        sites=(
                            WarmupSite(origin + "/", dwell=0.05, scroll_steps=1),
                            WarmupSite(origin + "/b", dwell=0.05, scroll_steps=1),
                        ),
                        rest=0.05,
                    )
                    report = await run_warmup(page, plan)
                    assert report["elapsed_s"] > 0
                    assert any(site["storage"]["cookies"] >= 1 for site in report["sites"])
                finally:
                    await browser.close()
        finally:
            server.close()

    asyncio.run(scenario())
