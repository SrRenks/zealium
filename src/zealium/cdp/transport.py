"""Transport contract used by the CDP connection.

A transport owns the bytes and the process that produces them; the connection
owns ids, futures and events. Keeping them apart is what lets tests drive the
protocol without a browser and lets the pipe implementation change without
touching dispatch.
"""

from __future__ import annotations

from typing import Protocol


class Transport(Protocol):
    """Minimal write-only view of a CDP transport."""

    async def write(self, data: bytes) -> None: ...

    async def close(self) -> None: ...
