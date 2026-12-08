"""HTTP/2 SETTINGS parsing and formatting."""

from __future__ import annotations

import pytest

from zealium.network.http2 import PREFACE, format_settings, parse_settings


def _frame(pairs: list[tuple[int, int]], flags: int = 0) -> bytes:
    payload = b"".join(
        key.to_bytes(2, "big") + value.to_bytes(4, "big") for key, value in pairs
    )
    return (
        len(payload).to_bytes(3, "big")
        + bytes([4, flags])
        + (0).to_bytes(4, "big")
        + payload
    )


def test_parse_settings_from_preface() -> None:
    captured = PREFACE + _frame([(1, 65536), (2, 0), (4, 6291456), (6, 262144)])
    pairs = parse_settings(captured)
    assert pairs == [(1, 65536), (2, 0), (4, 6291456), (6, 262144)]
    assert format_settings(pairs) == "1:65536;2:0;4:6291456;6:262144"


def test_settings_ack_is_skipped() -> None:
    captured = PREFACE + _frame([], flags=1) + _frame([(1, 65536)])
    assert parse_settings(captured) == [(1, 65536)]


def test_malformed_settings_are_refused() -> None:
    with pytest.raises(ValueError):
        parse_settings(PREFACE + _frame([(1, 65536)])[:-1])
