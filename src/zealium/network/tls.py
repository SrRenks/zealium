"""Capture and parse a TLS ClientHello, and derive its JA3.

Chrome is pointed at a loopback listener that reads the first handshake bytes
and closes. The certificate is never validated because the handshake never
completes; the ClientHello is exactly what Chrome sends to any site.
"""

from __future__ import annotations

import asyncio
import hashlib

from ..errors import TlsError

_HANDSHAKE = 22
_CLIENT_HELLO = 1


def parse_client_hello(data: bytes) -> dict:
    """Parse a captured ClientHello and return its fields with JA3."""

    handshake = _handshake_bytes(data)
    if not handshake or handshake[0] != _CLIENT_HELLO:
        raise TlsError("capture does not start with a ClientHello")
    try:
        body = handshake[4:]
        version = _u16(body, 0)
        cursor = 2 + 32
        session_length = body[cursor]
        cursor += 1 + session_length
        cipher_length = _u16(body, cursor)
        cursor += 2
        ciphers = [_u16(body, cursor + index * 2) for index in range(cipher_length // 2)]
        cursor += cipher_length
        compression_length = body[cursor]
        cursor += 1 + compression_length
        extensions = _extensions(body, cursor)
    except (IndexError, ValueError) as exc:
        raise TlsError("malformed ClientHello") from exc
    curves = _supported_groups(extensions)
    formats = _point_formats(extensions)
    ja4 = _ja4(version, ciphers, extensions)
    ja3_string = ",".join(
        (
            str(version),
            "-".join(str(cipher) for cipher in ciphers),
            "-".join(str(extension) for extension, _ in extensions),
            "-".join(str(curve) for curve in curves),
            "-".join(str(item) for item in formats),
        )
    )
    return {
        "version": version,
        "ciphers": ciphers,
        "extensions": [extension for extension, _ in extensions],
        "curves": curves,
        "formats": formats,
        "ja3": hashlib.md5(ja3_string.encode("ascii")).hexdigest(),
        "ja3_string": ja3_string,
        "ja4": ja4,
    }


def _handshake_bytes(data: bytes) -> bytes:
    if len(data) < 5:
        raise TlsError("capture is too short")
    payload = bytearray()
    offset = 0
    while offset + 5 <= len(data):
        if data[offset] != _HANDSHAKE:
            raise TlsError("capture is not a TLS handshake record")
        length = int.from_bytes(data[offset + 3 : offset + 5], "big")
        payload.extend(data[offset + 5 : offset + 5 + length])
        offset += 5 + length
        if len(payload) >= 4:
            needed = int.from_bytes(payload[1:4], "big")
            if len(payload) >= 4 + needed:
                return bytes(payload[: 4 + needed])
    raise TlsError("ClientHello is incomplete")


def _extensions(body: bytes, cursor: int) -> list[tuple[int, bytes]]:
    if cursor + 2 > len(body):
        return []
    length = _u16(body, cursor)
    end = cursor + 2 + length
    cursor += 2
    extensions: list[tuple[int, bytes]] = []
    while cursor + 4 <= end:
        extension = _u16(body, cursor)
        size = _u16(body, cursor + 2)
        extensions.append((extension, body[cursor + 4 : cursor + 4 + size]))
        cursor += 4 + size
    return extensions


def _supported_groups(extensions: list[tuple[int, bytes]]) -> list[int]:
    for extension, payload in extensions:
        if extension == 10 and len(payload) >= 2:
            length = _u16(payload, 0)
            return [_u16(payload, 2 + index * 2) for index in range(length // 2)]
    return []


def _point_formats(extensions: list[tuple[int, bytes]]) -> list[int]:
    for extension, payload in extensions:
        if extension == 11 and payload:
            return list(payload[1 : 1 + payload[0]])
    return []


def _ja4(version: int, ciphers: list[int], extensions: list[tuple[int, bytes]]) -> str:
    """Return the JA4 fingerprint of a parsed ClientHello."""

    versions = _supported_versions(extensions)
    chosen = max(versions) if versions else version
    version_tag = {0x0304: "13", 0x0303: "12", 0x0302: "11", 0x0301: "10"}.get(chosen, "00")
    sni = "d" if any(extension == 0 for extension, _ in extensions) else "i"
    alpn = _alpn_values(extensions)
    alpn_tag = f"{alpn[0][0]}{alpn[0][-1]}" if alpn and alpn[0] else "00"
    cipher_codes = sorted(
        {f"{cipher:04x}" for cipher in ciphers if not _is_grease(cipher)}
    )
    extension_codes = sorted(
        {f"{extension:04x}" for extension, _ in extensions if extension not in (0, 16)}
    )
    signature_algorithms = _signature_algorithms(extensions)
    signature_part = ""
    if signature_algorithms:
        codes = ",".join(
            f"{algorithm:04x}"
            for algorithm in sorted(signature_algorithms)
            if not _is_grease(algorithm)
        )
        signature_part = "_" + codes
    extension_text = ",".join(extension_codes) + signature_part
    cipher_hash = hashlib.sha256(",".join(cipher_codes).encode("ascii")).hexdigest()[:12]
    extension_hash = hashlib.sha256(extension_text.encode("ascii")).hexdigest()[:12]
    prefix = (
        f"t{version_tag}{sni}{len(cipher_codes):02d}{len(extension_codes):02d}{alpn_tag}"
    )
    return f"{prefix}_{cipher_hash}_{extension_hash}"


def _is_grease(value: int) -> bool:
    return value & 0x0F0F == 0x0A0A


def _supported_versions(extensions: list[tuple[int, bytes]]) -> list[int]:
    for extension, payload in extensions:
        if extension == 43 and len(payload) >= 1:
            length = payload[0]
            return [_u16(payload, 1 + index * 2) for index in range(length // 2)]
    return []


def _alpn_values(extensions: list[tuple[int, bytes]]) -> list[bytes]:
    for extension, payload in extensions:
        if extension != 16 or len(payload) < 2:
            continue
        total = _u16(payload, 0)
        cursor = 2
        values: list[bytes] = []
        while cursor < 2 + total and cursor < len(payload):
            size = payload[cursor]
            values.append(payload[cursor + 1 : cursor + 1 + size])
            cursor += 1 + size
        return values
    return []


def _signature_algorithms(extensions: list[tuple[int, bytes]]) -> list[int]:
    for extension, payload in extensions:
        if extension == 13 and len(payload) >= 2:
            length = _u16(payload, 0)
            return [_u16(payload, 2 + index * 2) for index in range(length // 2)]
    return []


def _u16(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 2], "big")


class ClientHelloCapture:
    """A loopback listener that captures one ClientHello and closes."""

    def __init__(self) -> None:
        self._server: asyncio.AbstractServer | None = None
        self._future: asyncio.Future[bytes] | None = None
        self._port = 0

    @property
    def port(self) -> int:
        return self._port

    async def start(self) -> "ClientHelloCapture":
        self._future = asyncio.get_running_loop().create_future()
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        self._port = int(self._server.sockets[0].getsockname()[1])
        return self

    async def wait(self, timeout: float = 10.0) -> bytes:
        if self._future is None:
            raise TlsError("capture was not started")
        return await asyncio.wait_for(self._future, timeout)

    async def close(self) -> None:
        if self._server is not None:
            self._server.close()
            try:
                await self._server.wait_closed()
            except Exception:
                pass
            self._server = None

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        buffer = bytearray()
        try:
            while self._future is not None and not self._future.done():
                chunk = await reader.read(4096)
                if not chunk:
                    break
                buffer.extend(chunk)
                try:
                    parse_client_hello(bytes(buffer))
                except TlsError:
                    continue
                self._future.set_result(bytes(buffer))
                break
        finally:
            if buffer and self._future is not None and not self._future.done():
                self._future.set_result(bytes(buffer))
            writer.close()
