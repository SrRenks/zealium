"""Parse HTTP/2 SETTINGS from a captured connection preface.

The engine cannot present a trusted certificate to Chrome, so a live loopback
capture needs a test CA. The parser is the reusable part; the capture fixture
is built from recorded bytes.
"""

from __future__ import annotations

PREFACE = b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n"
_SETTINGS = 4
_FRAME_HEADER = 9


def parse_settings(data: bytes) -> list[tuple[int, int]]:
    """Return the SETTINGS pairs from a preface or a SETTINGS payload."""

    if data.startswith(PREFACE):
        body = _settings_payload(data[len(PREFACE) :])
    else:
        body = _settings_payload(data)
    if len(body) % 6:
        raise ValueError("SETTINGS payload is not a multiple of six bytes")
    return [
        (int.from_bytes(body[index : index + 2], "big"),
         int.from_bytes(body[index + 2 : index + 6], "big"))
        for index in range(0, len(body), 6)
    ]


def _settings_payload(frames: bytes) -> bytes:
    cursor = 0
    while cursor + _FRAME_HEADER <= len(frames):
        length = int.from_bytes(frames[cursor : cursor + 3], "big")
        frame_type = frames[cursor + 3]
        flags = frames[cursor + 4]
        payload = frames[cursor + _FRAME_HEADER : cursor + _FRAME_HEADER + length]
        cursor += _FRAME_HEADER + length
        if frame_type == _SETTINGS and not flags & 0x1:
            return payload
    raise ValueError("no non-ACK SETTINGS frame found")


def format_settings(pairs: list[tuple[int, int]]) -> str:
    """Format SETTINGS like Chrome's HTTP/2 fingerprint label."""

    return ";".join(f"{key}:{value}" for key, value in pairs)
