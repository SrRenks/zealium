"""End-to-end transport tests against a fake CDP browser over a real pipe."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import pytest

from zealium.browser.supervisor import stop_process
from zealium.cdp import targets
from zealium.cdp.connection import Connection
from zealium.cdp.pipe import PipeTransport

FAKE = Path(__file__).resolve().parents[1] / "fixtures" / "fake_cdp_browser.py"

pytestmark = pytest.mark.skipif(
    os.name == "nt",
    reason="the fake browser uses POSIX file descriptors 3 and 4",
)


def test_pipe_round_trip() -> None:
    async def scenario() -> None:
        transport = await PipeTransport.spawn([sys.executable, str(FAKE)])
        connection = Connection(transport)
        transport.start(connection.receive, connection.closed_by_transport)
        try:
            version = await connection.send("Browser.getVersion")
            assert version["product"].startswith("FakeChrome")
            target_id = await targets.create_target(connection)
            session = await targets.attach(connection, target_id)
            await session.send("Page.enable")
            await session.send("Page.navigate", {"url": "https://example.test"})
            result = await session.send(
                "Runtime.evaluate",
                {"expression": "document.title", "returnByValue": True},
            )
            assert result["result"]["value"] == "Fake Title"
        finally:
            await connection.close()
            await stop_process(transport.process)

    asyncio.run(scenario())


def test_pipe_reports_close_when_browser_exits() -> None:
    async def scenario() -> None:
        transport = await PipeTransport.spawn(
            [sys.executable, "-c", "import time; time.sleep(0.2)"]
        )
        connection = Connection(transport)
        closed = asyncio.get_running_loop().create_future()

        def on_close(failure: BaseException | None) -> None:
            connection.closed_by_transport(failure)
            if not closed.done():
                closed.set_result(failure)

        transport.start(connection.receive, on_close)
        await asyncio.wait_for(closed, 3.0)
        assert connection.closed
        await stop_process(transport.process)

    asyncio.run(scenario())
