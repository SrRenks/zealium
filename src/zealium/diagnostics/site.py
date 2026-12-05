"""A local page the doctor can trust.

about:blank is not a secure context, so several real signals are absent there:
User-Agent Client Hints and mediaDevices are the obvious ones. Serving a blank
page from 127.0.0.1 gives the doctor a secure, offline origin that behaves like a
site without depending on the network.
"""

from __future__ import annotations

import asyncio
import contextlib

_BODY = (
    b"<!doctype html><html><head><title>Zealium doctor</title></head>"
    b"<body><h1>doctor</h1></body></html>"
)


class DoctorSite:
    """A one-page HTTP server on loopback."""

    def __init__(self, body: bytes | None = None) -> None:
        self._server: asyncio.AbstractServer | None = None
        self._port = 0
        self._body = body or _BODY

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._port}/"

    async def start(self) -> "DoctorSite":
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        self._port = int(self._server.sockets[0].getsockname()[1])
        return self

    async def close(self) -> None:
        if self._server is not None:
            self._server.close()
            with contextlib.suppress(Exception):
                await self._server.wait_closed()
            self._server = None

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            await reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            writer.close()
            return
        head = (
            b"HTTP/1.1 200 OK\r\n"
            b"Content-Type: text/html; charset=utf-8\r\n"
            b"Content-Length: " + str(len(self._body)).encode() + b"\r\n"
            b"Connection: close\r\n\r\n"
        )
        try:
            writer.write(head + self._body)
            await writer.drain()
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()
