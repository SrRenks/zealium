"""NUL-delimited JSON framing for the Chromium DevTools pipe.

Both directions use one JSON object per frame, terminated by a zero byte. The
decoder is incremental: a read may end anywhere, including inside a frame.
"""

from __future__ import annotations

import json
from typing import Any

from ..errors import TransportError

MAX_MESSAGE_BYTES = 64 * 1024 * 1024
_DELIMITER = b"\x00"


def encode(message: dict[str, Any]) -> bytes:
    """Serialize one CDP message as a NUL-terminated JSON frame."""

    payload = json.dumps(message, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if len(payload) > MAX_MESSAGE_BYTES:
        raise TransportError(
            "CDP frame exceeds the size limit",
            context={"size": len(payload), "limit": MAX_MESSAGE_BYTES},
        )
    return payload + _DELIMITER


class Decoder:
    """Incremental decoder for NUL-terminated JSON frames."""

    def __init__(self, max_bytes: int = MAX_MESSAGE_BYTES) -> None:
        self._buffer = bytearray()
        self._max_bytes = max_bytes
        self._broken = False

    def feed(self, chunk: bytes) -> list[dict[str, Any]]:
        """Consume a read and return every complete message it carried."""

        if self._broken:
            raise TransportError("CDP decoder is closed after a framing error")
        self._buffer.extend(chunk)
        frames: list[dict[str, Any]] = []
        while True:
            index = self._buffer.find(_DELIMITER)
            if index < 0:
                break
            raw = bytes(self._buffer[:index])
            del self._buffer[: index + 1]
            if not raw:
                continue
            frames.append(self._decode(raw))
        if len(self._buffer) > self._max_bytes:
            self._broken = True
            raise TransportError(
                "CDP frame exceeds the size limit",
                context={"buffered": len(self._buffer), "limit": self._max_bytes},
            )
        return frames

    def _decode(self, raw: bytes) -> dict[str, Any]:
        try:
            message = json.loads(raw)
        except json.JSONDecodeError as exc:
            self._broken = True
            raise TransportError(
                "CDP frame is not valid JSON",
                context={"error": str(exc), "preview": raw[:120].decode("utf-8", "replace")},
            ) from exc
        if not isinstance(message, dict):
            self._broken = True
            raise TransportError(
                "CDP frame is not a JSON object",
                context={"type": type(message).__name__},
            )
        return message
