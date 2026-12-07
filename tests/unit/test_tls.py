"""ClientHello parsing and JA3 from a generated handshake."""

from __future__ import annotations

import hashlib
import ssl

import pytest

from zealium.network.tls import parse_client_hello


def _client_hello() -> bytes:
    context = ssl.create_default_context()
    incoming = ssl.MemoryBIO()
    outgoing = ssl.MemoryBIO()
    handshake = context.wrap_bio(incoming, outgoing, server_side=False, server_hostname="localhost")
    with pytest.raises(ssl.SSLWantReadError):
        handshake.do_handshake()
    return outgoing.read()


def test_parse_generated_client_hello() -> None:
    info = parse_client_hello(_client_hello())
    assert info["version"] >= 0x0301
    assert info["ciphers"]
    assert info["extensions"]
    assert len(info["ja3"]) == 32
    int(info["ja3"], 16)
    prefix, cipher_hash, extension_hash = info["ja4"].split("_")
    assert prefix.startswith("t")
    assert prefix.endswith("00") or prefix[-2:].isalnum()
    assert len(cipher_hash) == 12
    assert len(extension_hash) == 12
    assert info["ja4"].startswith("t13")


def test_ja3_is_deterministic() -> None:
    first = parse_client_hello(_client_hello())
    second = parse_client_hello(_client_hello())
    assert first["ja3"] == second["ja3"]
    assert first["ja4"] == second["ja4"]


def test_ja4_marks_sni_presence() -> None:
    with_sni = parse_client_hello(_client_hello())
    assert with_sni["ja4"][3] == "d"


def test_truncated_capture_is_refused() -> None:
    from zealium.errors import TlsError

    with pytest.raises(TlsError):
        parse_client_hello(b"\x16\x03\x01")
