"""CDP command dispatch and event fan-out.

The connection matches responses to pending futures by id, turns protocol errors
into CdpError, enforces the method allowlist, and hands events to subscribers.
It never enables a domain on its own; enabling is a decision made by the page or
the identity layer, where it can be justified.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
import os
from collections.abc import Awaitable, Callable
from typing import Any

from ..errors import CdpError, TargetClosed, Timeout
from .framing import encode
from .methods import check
from .transport import Transport

EventHandler = Callable[[dict[str, Any]], Awaitable[None] | None]

_LOGGER = logging.getLogger(__name__)


class Connection:
    """One CDP connection, shared by the browser session and its child sessions."""

    def __init__(self, transport: Transport, *, default_timeout: float = 30.0) -> None:
        self._transport = transport
        self._default_timeout = default_timeout
        self._loop = asyncio.get_running_loop()
        self._next_id = 0
        self._pending: dict[int, asyncio.Future[dict[str, Any]]] = {}
        self._listeners: dict[str, list[EventHandler]] = {}
        self._closed = False
        self._tasks: set[asyncio.Task[Any]] = set()

    @property
    def closed(self) -> bool:
        return self._closed

    async def send(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        *,
        session_id: str | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Send one command and wait for its result."""

        check(method, session_id)
        audit = os.environ.get("ZEALIUM_CDP_AUDIT_FILE")
        if audit:
            try:
                with open(audit, "a", encoding="utf-8") as handle:
                    handle.write(
                        json.dumps(
                            {
                                "method": method,
                                "session": session_id,
                                "params": sorted((params or {}).keys()),
                            }
                        )
                        + "\n"
                    )
            except OSError:
                pass
        if self._closed:
            raise TargetClosed(
                "CDP connection is closed",
                context={"method": method},
            )
        command_id = self._next_id
        self._next_id += 1
        message: dict[str, Any] = {"id": command_id, "method": method}
        if params:
            message["params"] = params
        if session_id:
            message["sessionId"] = session_id
        future: asyncio.Future[dict[str, Any]] = self._loop.create_future()
        self._pending[command_id] = future
        try:
            await self._transport.write(encode(message))
            deadline = self._default_timeout if timeout is None else timeout
            return await asyncio.wait_for(future, deadline)
        except asyncio.TimeoutError as exc:
            raise Timeout(
                f"CDP command {method} timed out after {deadline:.1f}s",
                context={"method": method},
            ) from exc
        finally:
            self._pending.pop(command_id, None)

    def receive(self, message: dict[str, Any]) -> None:
        """Handle one decoded frame from the transport."""

        command_id = message.get("id")
        if command_id is not None:
            self._resolve(command_id, message)
            return
        method = message.get("method")
        if isinstance(method, str):
            self._dispatch(method, message)

    def _resolve(self, command_id: Any, message: dict[str, Any]) -> None:
        future = self._pending.pop(command_id, None)
        if future is None or future.done():
            return
        error = message.get("error")
        if error:
            future.set_exception(
                CdpError(
                    str(error.get("message", "CDP error")),
                    code=error.get("code"),
                    data=error.get("data"),
                )
            )
            return
        future.set_result(message.get("result") or {})

    def _dispatch(self, method: str, message: dict[str, Any]) -> None:
        for handler in list(self._listeners.get(method, ())):
            try:
                result = handler(message)
            except Exception:
                _LOGGER.exception("CDP event handler failed for %s", method)
                continue
            if inspect.isawaitable(result):
                task = self._loop.create_task(result)
                self._tasks.add(task)
                task.add_done_callback(self._on_task_done)

    def _on_task_done(self, task: asyncio.Task[Any]) -> None:
        self._tasks.discard(task)
        if not task.cancelled() and task.exception() is not None:
            _LOGGER.error("CDP async handler failed", exc_info=task.exception())

    def add_listener(self, method: str, handler: EventHandler) -> None:
        self._listeners.setdefault(method, []).append(handler)

    def remove_listener(self, method: str, handler: EventHandler) -> None:
        handlers = self._listeners.get(method)
        if not handlers:
            return
        try:
            handlers.remove(handler)
        except ValueError:
            return
        if not handlers:
            self._listeners.pop(method, None)

    def closed_by_transport(self, failure: BaseException | None = None) -> None:
        """Fail every pending command when the pipe ends."""

        if self._closed:
            return
        self._closed = True
        reason = str(failure) if failure else "browser connection closed"
        for future in list(self._pending.values()):
            if not future.done():
                future.set_exception(TargetClosed(reason, context={"reason": reason}))
        self._pending.clear()

    async def close(self, *, reason: str = "CDP connection closed") -> None:
        """Close the transport and fail anything still waiting."""

        if not self._closed:
            for future in list(self._pending.values()):
                if not future.done():
                    future.set_exception(TargetClosed(reason, context={"reason": reason}))
            self._pending.clear()
            self._closed = True
        try:
            await self._transport.close()
        except Exception:
            _LOGGER.exception("closing CDP transport failed")
        for task in list(self._tasks):
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
