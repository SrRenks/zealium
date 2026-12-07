"""Local proxy relay.

Chrome is pointed at the relay, and the relay forwards through the real upstream
proxy with credentials. This keeps proxy passwords out of argv and process
listings, keeps DNS resolution at the upstream, and gives the engine one place
to fail closed: a broken upstream never falls back to a direct connection.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import struct
from urllib.parse import urlsplit

from ..errors import ProxyError
from ..types import ProxySpec


class ProxyRelay:
    """A loopback HTTP proxy that tunnels through an authenticated upstream."""

    def __init__(self, upstream: ProxySpec, *, host: str = "127.0.0.1") -> None:
        self._upstream = upstream
        self._host = host
        self._server: asyncio.AbstractServer | None = None
        self._port = 0

    @property
    def port(self) -> int:
        return self._port

    @property
    def url(self) -> str:
        return f"http://{self._host}:{self._port}"

    async def start(self) -> "ProxyRelay":
        self._server = await asyncio.start_server(
            self._handle,
            self._host,
            0,
            limit=64 * 1024,
        )
        socket = self._server.sockets[0]
        self._port = int(socket.getsockname()[1])
        return self

    async def check(self, *, timeout: float = 5.0) -> dict:
        """Perform one CONNECT through the relay and report the outcome."""

        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self._host, self._port), timeout
            )
        except (OSError, asyncio.TimeoutError) as exc:
            return {"ok": False, "status": None, "error": str(exc)}
        try:
            writer.write(
                b"CONNECT example.com:443 HTTP/1.1\r\nHost: example.com:443\r\n\r\n"
            )
            await writer.drain()
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout)
        except (OSError, asyncio.IncompleteReadError, asyncio.TimeoutError) as exc:
            return {"ok": False, "status": None, "error": str(exc)}
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()
        first = head.split(b"\r\n", 1)[0].decode("latin-1", "replace")
        parts = first.split(" ")
        status = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
        return {
            "ok": status == 200,
            "status": status,
            "error": None if status == 200 else first,
        }

    async def close(self) -> None:
        if self._server is not None:
            self._server.close()
            with contextlib.suppress(Exception):
                await self._server.wait_closed()
            self._server = None

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            head = await reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            writer.close()
            return
        try:
            method, target, version, headers = _parse_head(head)
            if method.upper() == "CONNECT":
                host, port = _split_host_port(target)
                upstream_reader, upstream_writer = await self._tunnel(host, port)
                writer.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
                await writer.drain()
            else:
                upstream_reader, upstream_writer = await self._forward_plain(
                    method, target, version, headers
                )
            await _pipe(reader, writer, upstream_reader, upstream_writer)
        except ProxyError as exc:
            _respond(writer, 502, str(exc))
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()

    async def _tunnel(self, host: str, port: int) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        scheme = urlsplit(self._upstream.url).scheme.lower()
        if scheme in ("http", "https"):
            return await self._http_tunnel(host, port)
        if scheme in ("socks5", "socks5h"):
            return await self._socks_tunnel(host, port)
        raise ProxyError(
            f"unsupported proxy scheme {scheme!r}",
            context={"scheme": scheme},
        )

    async def _http_tunnel(self, host: str, port: int) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        reader, writer = await self._connect_upstream()
        request = [f"CONNECT {host}:{port} HTTP/1.1", f"Host: {host}:{port}"]
        authorization = _basic_auth(self._upstream)
        if authorization:
            request.append(f"Proxy-Authorization: {authorization}")
        writer.write(("\r\n".join(request) + "\r\n\r\n").encode("latin-1"))
        await writer.drain()
        status = await reader.readline()
        while True:
            line = await reader.readline()
            if line in (b"\r\n", b"\n", b""):
                break
        if b" 200 " not in status:
            writer.close()
            raise ProxyError(
                "the upstream proxy refused CONNECT",
                context={"status": status.decode("latin-1", "replace").strip()},
            )
        return reader, writer

    async def _socks_tunnel(self, host: str, port: int) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        reader, writer = await self._connect_upstream()
        methods = b"\x05\x01\x00"
        if self._upstream.username:
            methods = b"\x05\x01\x02"
        writer.write(methods)
        await writer.drain()
        greeting = await reader.readexactly(2)
        if greeting[0] != 5:
            writer.close()
            raise ProxyError("upstream is not a SOCKS5 server")
        if greeting[1] == 2:
            await self._socks_auth(reader, writer)
        elif greeting[1] != 0:
            writer.close()
            raise ProxyError("upstream rejected every SOCKS5 auth method")
        connect = b"\x05\x01\x00\x03" + bytes([len(host)]) + host.encode("idna")
        connect += struct.pack("!H", port)
        writer.write(connect)
        await writer.drain()
        reply = await reader.readexactly(4)
        if reply[0] != 5 or reply[1] != 0:
            writer.close()
            raise ProxyError(
                "the SOCKS5 upstream refused the connection",
                context={"code": reply[1] if len(reply) > 1 else None},
            )
        await _drain_socks_address(reader, reply[3])
        return reader, writer

    async def _socks_auth(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        username = (self._upstream.username or "").encode("utf-8")
        password = (self._upstream.password or "").encode("utf-8")
        writer.write(b"\x01" + bytes([len(username)]) + username + bytes([len(password)]) + password)
        await writer.drain()
        reply = await reader.readexactly(2)
        if reply[1] != 0:
            writer.close()
            raise ProxyError("the SOCKS5 upstream rejected the credentials")

    async def _connect_upstream(self) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        parsed = urlsplit(self._upstream.url)
        host = parsed.hostname
        port = parsed.port or (1080 if parsed.scheme.startswith("socks") else 3128)
        if not host:
            raise ProxyError("proxy URL has no host", context={"url": parsed.geturl()})
        return await asyncio.open_connection(host, port)

    async def _forward_plain(
        self,
        method: str,
        target: str,
        version: str,
        headers: list[tuple[str, str]],
    ) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        scheme = urlsplit(self._upstream.url).scheme.lower()
        if scheme not in ("http", "https"):
            raise ProxyError("plain HTTP through a SOCKS5 upstream is not supported yet")
        parsed = urlsplit(target)
        if parsed.scheme not in ("http", ""):
            raise ProxyError(f"unsupported request target {target!r}")
        host = parsed.hostname
        port = parsed.port or 80
        if not host:
            raise ProxyError(f"request target has no host: {target!r}")
        reader, writer = await self._connect_upstream()
        request = [f"{method} {target} HTTP/1.1"]
        authorization = _basic_auth(self._upstream)
        if authorization:
            request.append(f"Proxy-Authorization: {authorization}")
        for name, value in headers:
            if name.lower() in ("proxy-authorization", "proxy-connection", "connection"):
                continue
            request.append(f"{name}: {value}")
        writer.write(("\r\n".join(request) + "\r\n\r\n").encode("latin-1"))
        await writer.drain()
        return reader, writer


def _parse_head(head: bytes) -> tuple[str, str, str, list[tuple[str, str]]]:
    lines = head.decode("latin-1").split("\r\n")
    parts = lines[0].split(" ", 2)
    if len(parts) != 3:
        raise ProxyError("malformed request line")
    method, target, version = parts
    headers: list[tuple[str, str]] = []
    for line in lines[1:]:
        if not line:
            continue
        name, separator, value = line.partition(":")
        if not separator:
            continue
        headers.append((name.strip(), value.strip()))
    return method, target, version, headers


def _split_host_port(target: str) -> tuple[str, int]:
    host, separator, port = target.rpartition(":")
    if not separator or not host:
        raise ProxyError(f"CONNECT target has no port: {target!r}")
    try:
        return host.strip("[]"), int(port)
    except ValueError as exc:
        raise ProxyError(f"CONNECT target has an invalid port: {target!r}") from exc


def _basic_auth(upstream: ProxySpec) -> str | None:
    if not upstream.username:
        return None
    token = base64.b64encode(
        f"{upstream.username}:{upstream.password or ''}".encode("utf-8")
    ).decode("ascii")
    return f"Basic {token}"


async def _drain_socks_address(reader: asyncio.StreamReader, address_type: int) -> None:
    if address_type == 1:
        await reader.readexactly(4)
    elif address_type == 3:
        length = (await reader.readexactly(1))[0]
        await reader.readexactly(length)
    elif address_type == 4:
        await reader.readexactly(16)
    else:
        raise ProxyError(f"unknown SOCKS5 address type {address_type}")
    await reader.readexactly(2)


async def _pipe(
    client_reader: asyncio.StreamReader,
    client_writer: asyncio.StreamWriter,
    upstream_reader: asyncio.StreamReader,
    upstream_writer: asyncio.StreamWriter,
) -> None:
    async def copy(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            while True:
                chunk = await reader.read(65536)
                if not chunk:
                    break
                writer.write(chunk)
                await writer.drain()
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            with contextlib.suppress(Exception):
                writer.write_eof()

    await asyncio.gather(
        copy(client_reader, upstream_writer),
        copy(upstream_reader, client_writer),
    )
    upstream_writer.close()
    with contextlib.suppress(Exception):
        await upstream_writer.wait_closed()


def _respond(writer: asyncio.StreamWriter, status: int, reason: str) -> None:
    body = reason.encode("utf-8", "replace")
    head = (
        f"HTTP/1.1 {status} Bad Gateway\r\n"
        f"Content-Length: {len(body)}\r\n"
        "Connection: close\r\n\r\n"
    ).encode("latin-1")
    with contextlib.suppress(Exception):
        writer.write(head + body)
