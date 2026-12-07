"""Relay: authenticated CONNECT and SOCKS5 tunnels through fake upstreams."""

from __future__ import annotations

import asyncio
import base64

from zealium.network.relay import ProxyRelay
from zealium.types import ProxySpec


def _basic(user: str = "user", password: str = "pass") -> str:
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return f"Basic {token}"


async def _echo(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while True:
            data = await reader.read(65536)
            if not data:
                break
            writer.write(data)
            await writer.drain()
    finally:
        writer.close()


async def _forward(
    client_reader: asyncio.StreamReader,
    client_writer: asyncio.StreamWriter,
    upstream_reader: asyncio.StreamReader,
    upstream_writer: asyncio.StreamWriter,
) -> None:
    async def copy(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            while True:
                data = await reader.read(65536)
                if not data:
                    break
                writer.write(data)
                await writer.drain()
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            try:
                writer.close()
            except Exception:
                pass

    await asyncio.gather(
        copy(client_reader, upstream_writer),
        copy(upstream_reader, client_writer),
    )


def _http_proxy(auth: str, fail: bool = False):
    async def handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            head = await reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            writer.close()
            return
        if fail or auth.encode() not in head:
            writer.write(b"HTTP/1.1 407 Proxy Authentication Required\r\nContent-Length: 0\r\n\r\n")
            await writer.drain()
            writer.close()
            return
        line = head.split(b"\r\n", 1)[0].decode()
        method, target, _ = line.split(" ")
        assert method == "CONNECT"
        host, port = target.rsplit(":", 1)
        upstream_reader, upstream_writer = await asyncio.open_connection(host, int(port))
        writer.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
        await writer.drain()
        await _forward(reader, writer, upstream_reader, upstream_writer)

    return handler


def _socks5_proxy(user: str = "user", password: str = "pass"):
    async def handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        greeting = await reader.readexactly(2)
        methods = await reader.readexactly(greeting[1])
        if 2 not in methods:
            writer.write(b"\x05\xff")
            await writer.drain()
            writer.close()
            return
        writer.write(b"\x05\x02")
        await writer.drain()
        header = await reader.readexactly(2)
        username = await reader.readexactly(header[1])
        length = (await reader.readexactly(1))[0]
        supplied = await reader.readexactly(length)
        if username != user.encode() or supplied != password.encode():
            writer.write(b"\x01\x01")
            await writer.drain()
            writer.close()
            return
        writer.write(b"\x01\x00")
        await writer.drain()
        request = await reader.readexactly(4)
        if request[3] != 3:
            raise AssertionError(f"unexpected address type {request[3]}")
        size = (await reader.readexactly(1))[0]
        host = (await reader.readexactly(size)).decode()
        port = int.from_bytes(await reader.readexactly(2), "big")
        upstream_reader, upstream_writer = await asyncio.open_connection(host, port)
        writer.write(b"\x05\x00\x00\x01\x00\x00\x00\x00\x00\x00")
        await writer.drain()
        await _forward(reader, writer, upstream_reader, upstream_writer)

    return handler


def test_http_upstream_tunnel_with_auth() -> None:
    async def scenario() -> None:
        echo = await asyncio.start_server(_echo, "127.0.0.1", 0)
        echo_port = echo.sockets[0].getsockname()[1]
        proxy = await asyncio.start_server(_http_proxy(_basic()), "127.0.0.1", 0)
        proxy_port = proxy.sockets[0].getsockname()[1]
        relay = await ProxyRelay(
            ProxySpec(url=f"http://127.0.0.1:{proxy_port}", username="user", password="pass")
        ).start()
        try:
            reader, writer = await asyncio.open_connection("127.0.0.1", relay.port)
            writer.write(
                f"CONNECT 127.0.0.1:{echo_port} HTTP/1.1\r\nHost: 127.0.0.1:{echo_port}\r\n\r\n".encode()
            )
            await writer.drain()
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 2.0)
            assert b"200" in head
            writer.write(b"hello")
            await writer.drain()
            assert await asyncio.wait_for(reader.readexactly(5), 2.0) == b"hello"
            writer.close()
            await writer.wait_closed()
        finally:
            await relay.close()
            proxy.close()
            echo.close()

    asyncio.run(scenario())


def test_socks5_upstream_tunnel_with_auth() -> None:
    async def scenario() -> None:
        echo = await asyncio.start_server(_echo, "127.0.0.1", 0)
        echo_port = echo.sockets[0].getsockname()[1]
        proxy = await asyncio.start_server(_socks5_proxy(), "127.0.0.1", 0)
        proxy_port = proxy.sockets[0].getsockname()[1]
        relay = await ProxyRelay(
            ProxySpec(url=f"socks5://127.0.0.1:{proxy_port}", username="user", password="pass")
        ).start()
        try:
            reader, writer = await asyncio.open_connection("127.0.0.1", relay.port)
            writer.write(
                f"CONNECT 127.0.0.1:{echo_port} HTTP/1.1\r\nHost: 127.0.0.1:{echo_port}\r\n\r\n".encode()
            )
            await writer.drain()
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 2.0)
            assert b"200" in head
            writer.write(b"tunnel")
            await writer.drain()
            assert await asyncio.wait_for(reader.readexactly(6), 2.0) == b"tunnel"
            writer.close()
            await writer.wait_closed()
        finally:
            await relay.close()
            proxy.close()
            echo.close()

    asyncio.run(scenario())


def test_upstream_auth_failure_is_reported() -> None:
    async def scenario() -> None:
        proxy = await asyncio.start_server(_http_proxy(_basic(), fail=True), "127.0.0.1", 0)
        proxy_port = proxy.sockets[0].getsockname()[1]
        relay = await ProxyRelay(
            ProxySpec(url=f"http://127.0.0.1:{proxy_port}", username="user", password="pass")
        ).start()
        try:
            reader, writer = await asyncio.open_connection("127.0.0.1", relay.port)
            writer.write(b"CONNECT 127.0.0.1:9 HTTP/1.1\r\nHost: 127.0.0.1:9\r\n\r\n")
            await writer.drain()
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 2.0)
            assert b"502" in head
            writer.close()
            await writer.wait_closed()
        finally:
            await relay.close()
            proxy.close()

    asyncio.run(scenario())


def test_relay_health_reports_success_and_failure() -> None:
    async def scenario() -> None:
        proxy = await asyncio.start_server(_http_proxy(_basic()), "127.0.0.1", 0)
        proxy_port = proxy.sockets[0].getsockname()[1]
        relay = await ProxyRelay(
            ProxySpec(url=f"http://127.0.0.1:{proxy_port}", username="user", password="pass")
        ).start()
        try:
            healthy = await relay.check(timeout=2.0)
            assert healthy["ok"] is True
            assert healthy["status"] == 200
        finally:
            await relay.close()
            proxy.close()

        failing = await asyncio.start_server(_http_proxy(_basic(), fail=True), "127.0.0.1", 0)
        failing_port = failing.sockets[0].getsockname()[1]
        broken = await ProxyRelay(
            ProxySpec(url=f"http://127.0.0.1:{failing_port}", username="user", password="pass")
        ).start()
        try:
            result = await broken.check(timeout=2.0)
            assert result["ok"] is False
            assert result["status"] in (407, 502)
        finally:
            await broken.close()
            failing.close()

    asyncio.run(scenario())
