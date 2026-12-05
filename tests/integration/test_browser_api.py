"""Public API behaviour against the fake browser."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import pytest

from zealium.api.browser import Browser
from zealium.browser.launcher import Launched
from zealium.browser.profile_store import ProfileStore
from zealium.cdp.pipe import PipeTransport

FAKE = Path(__file__).resolve().parents[1] / "fixtures" / "fake_cdp_browser.py"

pytestmark = pytest.mark.skipif(
    os.name == "nt",
    reason="the fake browser uses POSIX file descriptors 3 and 4",
)


class FakeLauncher:
    """Starts the fake browser through the real pipe transport."""

    async def launch(self, profile, *, headless: bool = False) -> Launched:
        command = [sys.executable, str(FAKE)]
        transport = await PipeTransport.spawn(command)
        return Launched(process=transport.process, transport=transport, profile=profile)


def test_browser_opens_navigates_and_closes(tmp_path: Path) -> None:
    async def scenario() -> None:
        profile = ProfileStore(tmp_path).create("tester")
        browser = Browser(profile, FakeLauncher())
        await browser.start()
        try:
            assert browser.version["product"].startswith("FakeChrome")
            assert browser.capabilities.transport == "pipe"
            assert browser.host is not None
            assert browser.host.os == "linux"
            assert browser.host.chrome_major == 999
            assert browser.identity is not None
            assert browser.identity.os == "linux"
            assert browser.identity.locale == "en-US"
            page = await browser.new_page("https://example.test", wait="load")
            assert await page.title() == "Fake Title"
            assert await page.url() == "https://example.test"
            assert await page.content() == "<html><body>fake</body></html>"
            assert len(browser.pages) == 1
        finally:
            await browser.close()
        assert browser.pages == ()

    asyncio.run(scenario())


def test_browser_releases_the_profile_lock(tmp_path: Path) -> None:
    from zealium.browser.profile_store import ProfileLock

    async def scenario() -> None:
        profile = ProfileStore(tmp_path).create("locker")
        browser = Browser(profile, FakeLauncher())
        await browser.start()
        await browser.close()
        lock = ProfileLock(profile)
        lock.acquire()
        lock.release()

    asyncio.run(scenario())
