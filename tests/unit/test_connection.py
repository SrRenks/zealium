"""Connection: ids, futures, errors, listeners, close semantics."""

from __future__ import annotations

import asyncio
import json

import pytest

from zealium.cdp.connection import Connection
from zealium.errors import CdpError, ForbiddenCommand, TargetClosed, Timeout


class FakeTransport:
    def __init__(self) -> None:
        self.messages: list[dict] = []
        self.closed = False

    async def write(self, data: bytes) -> None:
        self.messages.append(json.loads(data[:-1]))

    async def close(self) -> None:
        self.closed = True


async def _until(predicate, limit: int = 50) -> None:
    for _ in range(limit):
        if predicate():
            return
        await asyncio.sleep(0)
    raise AssertionError("condition not reached")


def test_send_round_trip() -> None:
    async def scenario() -> None:
        transport = FakeTransport()
        connection = Connection(transport)
        task = asyncio.create_task(
            connection.send("Page.enable", {"value": 1}, session_id="S1", timeout=1.0)
        )
        await _until(lambda: bool(transport.messages))
        sent = transport.messages[0]
        assert sent["method"] == "Page.enable"
        assert sent["params"] == {"value": 1}
        assert sent["sessionId"] == "S1"
        connection.receive({"id": sent["id"], "sessionId": "S1", "result": {"ok": True}})
        assert await task == {"ok": True}

    asyncio.run(scenario())


def test_protocol_error_becomes_cdp_error() -> None:
    async def scenario() -> None:
        transport = FakeTransport()
        connection = Connection(transport)
        task = asyncio.create_task(connection.send("Page.enable", session_id="S1", timeout=1.0))
        await _until(lambda: bool(transport.messages))
        connection.receive(
            {"id": transport.messages[0]["id"], "error": {"code": -32000, "message": "boom"}}
        )
        with pytest.raises(CdpError) as caught:
            await task
        assert caught.value.code == -32000

    asyncio.run(scenario())


def test_timeout() -> None:
    async def scenario() -> None:
        connection = Connection(FakeTransport())
        with pytest.raises(Timeout):
            await connection.send("Page.enable", session_id="S1", timeout=0.01)

    asyncio.run(scenario())


def test_forbidden_method_never_reaches_the_transport() -> None:
    async def scenario() -> None:
        transport = FakeTransport()
        connection = Connection(transport)
        with pytest.raises(ForbiddenCommand):
            await connection.send("Runtime.enable")
        assert transport.messages == []

    asyncio.run(scenario())


def test_privileged_runtime_and_fetch_methods_are_forbidden() -> None:
    from zealium.cdp.methods import is_allowed

    for method in (
        "Runtime.addBinding",
        "Runtime.compileScript",
        "Runtime.getProperties",
        "Fetch.enable",
        "Network.setExtraHTTPHeaders",
        "Runtime.enable",
    ):
        assert is_allowed(method) is False, method
    assert is_allowed("Runtime.evaluate") is True


def test_audit_tap_records_methods_without_values(tmp_path, monkeypatch) -> None:
    audit = tmp_path / "cdp.jsonl"
    monkeypatch.setenv("ZEALIUM_CDP_AUDIT_FILE", str(audit))

    async def scenario() -> None:
        transport = FakeTransport()
        connection = Connection(transport)
        task = asyncio.create_task(
            connection.send(
                "Runtime.evaluate",
                {"expression": "2+2", "secret": "x"},
                session_id="S1",
                timeout=1.0,
            )
        )
        await _until(lambda: bool(transport.messages))
        connection.receive({"id": transport.messages[0]["id"], "result": {"ok": True}})
        await task

    asyncio.run(scenario())
    record = json.loads(audit.read_text(encoding="utf-8").strip())
    assert record["method"] == "Runtime.evaluate"
    assert record["params"] == ["expression", "secret"]
    assert "2+2" not in audit.read_text(encoding="utf-8")


def test_close_fails_pending_commands() -> None:
    async def scenario() -> None:
        transport = FakeTransport()
        connection = Connection(transport)
        task = asyncio.create_task(connection.send("Page.enable", session_id="S1", timeout=5.0))
        await _until(lambda: bool(transport.messages))
        await connection.close()
        with pytest.raises(TargetClosed):
            await task
        assert transport.closed

    asyncio.run(scenario())


def test_listener_receives_events() -> None:
    async def scenario() -> None:
        connection = Connection(FakeTransport())
        seen: list[dict] = []
        connection.add_listener("Page.loadEventFired", seen.append)
        connection.receive({"method": "Page.loadEventFired", "params": {"timestamp": 1}})
        assert seen == [{"method": "Page.loadEventFired", "params": {"timestamp": 1}}]
        connection.remove_listener("Page.loadEventFired", seen.append)

    asyncio.run(scenario())


def test_async_listener_is_awaited() -> None:
    async def scenario() -> None:
        connection = Connection(FakeTransport())
        seen: list[str] = []

        async def handler(message: dict) -> None:
            seen.append(message["method"])

        connection.add_listener("Page.loadEventFired", handler)
        connection.receive({"method": "Page.loadEventFired", "params": {}})
        await _until(lambda: bool(seen))
        assert seen == ["Page.loadEventFired"]

    asyncio.run(scenario())


def test_unmatched_response_is_ignored() -> None:
    async def scenario() -> None:
        connection = Connection(FakeTransport())
        connection.receive({"id": 999, "result": {}})
        assert connection.closed is False

    asyncio.run(scenario())
