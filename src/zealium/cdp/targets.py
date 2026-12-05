"""Target lifecycle: create, attach, close, auto-attach.

The engine never assumes a tab exists. It creates the target it wants, attaches
to it explicitly, and enables auto-attach so iframes and popups are tracked as
they appear instead of being discovered by polling.
"""

from __future__ import annotations

from .connection import Connection
from .session import Session


async def create_target(connection: Connection, url: str = "about:blank") -> str:
    """Create a new page target and return its id."""

    result = await connection.send("Target.createTarget", {"url": url})
    target_id = result.get("targetId")
    if not target_id:
        raise RuntimeError("Target.createTarget returned no targetId")
    return target_id


async def attach(connection: Connection, target_id: str) -> Session:
    """Attach to a target as a flattened session."""

    result = await connection.send(
        "Target.attachToTarget",
        {"targetId": target_id, "flatten": True},
    )
    session_id = result.get("sessionId")
    if not session_id:
        raise RuntimeError("Target.attachToTarget returned no sessionId")
    return Session(connection=connection, session_id=session_id, target_id=target_id)


async def close_target(connection: Connection, target_id: str) -> None:
    """Close a target by id. Missing targets are already closed."""

    await connection.send("Target.closeTarget", {"targetId": target_id})


async def enable_auto_attach(connection: Connection) -> None:
    """Track new targets (OOPIFs, popups, workers) as sessions."""

    await connection.send(
        "Target.setAutoAttach",
        {"autoAttach": True, "waitForDebuggerOnStart": True, "flatten": True},
    )
