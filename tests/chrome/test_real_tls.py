"""A real Chrome ClientHello captured on loopback."""

from __future__ import annotations

import asyncio
import os

import pytest

from zealium import Zealium
from zealium.network.tls import ClientHelloCapture, parse_client_hello

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]


def test_chrome_client_hello_parses(tmp_path) -> None:
    async def scenario() -> None:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            browser = await engine.open(engine.profile("tls"), headless=True)
            capture = await ClientHelloCapture().start()
            try:
                page = await browser.new_page()
                try:
                    await page.goto(f"https://127.0.0.1:{capture.port}/", wait="none")
                except Exception:
                    pass
                data = await capture.wait(10)
                info = parse_client_hello(data)
                assert len(info["ja3"]) == 32
                assert info["version"] in (0x0303,)
                assert info["ciphers"]
            finally:
                await capture.close()
                await browser.close()

    asyncio.run(scenario())
