"""Parse HTTP/2 SETTINGS from a captured connection preface.

The engine cannot present a trusted certificate to Chrome, so a live loopback
capture needs a test CA. The parser is the reusable part; the capture fixture
is built from recorded bytes.
"""

from __future__ import annotations

import re

PREFACE = b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n"
_SETTINGS = 4
_FRAME_HEADER = 9
_VERSION = re.compile(r"(\d+)")

_Chrome = tuple[tuple[int, int], ...]

BASELINES: dict[int, _Chrome] = {
    158: ((1, 65536), (2, 0), (4, 6291456), (6, 262144)),
}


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


def mapping_major(version: str | int) -> int | None:
    """Extract the Chrome major version from a version string."""

    if isinstance(version, int):
        return version
    match = _VERSION.search(version)
    return int(match.group(1)) if match else None


def baseline_for(version: str | int) -> _Chrome | None:
    """Return the recorded SETTINGS baseline for a Chrome version, if any."""

    major = mapping_major(version)
    return BASELINES.get(major) if major is not None else None


def compare_settings(
    observed: list[tuple[int, int]] | _Chrome,
    expected: _Chrome,
) -> dict:
    """Compare observed SETTINGS pairs with a baseline."""

    actual = dict(observed)
    wanted = dict(expected)
    missing = sorted(key for key in wanted if key not in actual)
    extra = sorted(key for key in actual if key not in wanted)
    changed = {
        str(key): {"observed": actual[key], "expected": wanted[key]}
        for key in sorted(wanted)
        if key in actual and actual[key] != wanted[key]
    }
    return {
        "ok": not missing and not extra and not changed,
        "missing": missing,
        "extra": extra,
        "changed": changed,
    }
