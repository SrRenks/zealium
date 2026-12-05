"""Child sessions on a flattened CDP connection.

Every target (page, iframe, worker) is addressed by the session id returned from
Target.attachToTarget with flatten enabled. Commands carry that id; events carry
it in the message, so pages can filter their own events.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .connection import Connection


@dataclass(frozen=True, slots=True)
class Session:
    """A flattened CDP session bound to one target."""

    connection: Connection
    session_id: str
    target_id: str

    async def send(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        *,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        return await self.connection.send(
            method,
            params,
            session_id=self.session_id,
            timeout=timeout,
        )
