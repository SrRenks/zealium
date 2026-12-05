"""Framing: NUL-delimited JSON in both directions."""

from __future__ import annotations

import pytest

from zealium.cdp import framing as framing_module
from zealium.cdp.framing import Decoder, encode
from zealium.errors import TransportError


def test_encode_terminates_with_one_nul() -> None:
    data = encode({"id": 1, "method": "Page.enable"})
    assert data.endswith(b"\x00")
    assert data.count(b"\x00") == 1
    assert data[:-1] == b'{"id":1,"method":"Page.enable"}'


def test_decoder_returns_every_frame_in_a_chunk() -> None:
    frames = Decoder().feed(encode({"a": 1}) + encode({"b": 2}))
    assert frames == [{"a": 1}, {"b": 2}]


def test_decoder_accepts_byte_at_a_time() -> None:
    payload = encode({"id": 7, "result": {"ok": True}})
    decoder = Decoder()
    frames: list[dict] = []
    for index in range(len(payload)):
        frames.extend(decoder.feed(payload[index : index + 1]))
    assert frames == [{"id": 7, "result": {"ok": True}}]


def test_decoder_skips_empty_frames() -> None:
    assert Decoder().feed(b"\x00\x00") == []


def test_decoder_rejects_invalid_json() -> None:
    with pytest.raises(TransportError):
        Decoder().feed(b"{not json}\x00")


def test_decoder_rejects_non_object() -> None:
    with pytest.raises(TransportError):
        Decoder().feed(b"[]\x00")


def test_decoder_rejects_oversized_frame() -> None:
    decoder = Decoder(max_bytes=8)
    with pytest.raises(TransportError):
        decoder.feed(b"0123456789")


def test_encoder_rejects_oversized_message(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(framing_module, "MAX_MESSAGE_BYTES", 16)
    with pytest.raises(TransportError):
        encode({"data": "x" * 32})
