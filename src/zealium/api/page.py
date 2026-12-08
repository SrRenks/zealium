"""A page (CDP target) with navigation, evaluation and waiting."""

from __future__ import annotations

import asyncio
import base64
import json
from pathlib import Path
from typing import Any

from ..cdp.connection import Connection
from ..cdp.session import Session
from ..cdp.targets import close_target
from ..errors import CdpError, LocatorError, Unsupported
from ..agent.locator import Locator, Match, Query
from ..agent.observe import Snapshot, observe
from ..artifacts.har import HarRecorder
from ..human.controller import HumanInput
from ..identity.apply import apply_overrides
from ..identity.facts import HostFacts
from ..stealth.injector import Injector
from ..types import Identity, Policy
from .frame import Frame

_WAIT_EVENTS = {
    "load": "Page.loadEventFired",
    "domcontentloaded": "Page.domContentEventFired",
}


class Page:
    """One attached target. Actions are explicit; waits are explicit."""

    def __init__(self, connection: Connection, session: Session, target_id: str) -> None:
        self._connection = connection
        self._session = session
        self._target_id = target_id
        self._closed = False
        self.policy: Policy | None = None
        self.identity: Identity | None = None
        self.host: HostFacts | None = None
        self.injector: Injector | None = None
        self._human: HumanInput | None = None
        self._har: HarRecorder | None = None
        self.input_backend = "cdp"
        self.user_agent: str | None = None
        self.user_agent_metadata: dict | None = None
        self._worlds: dict[str, int] = {}
        self._frame_id: str | None = None
        self.frame_sessions: dict[str, tuple[Any, str, str, str]] = {}
        self.frame_target_ids: dict[str, str] = {}

    def __repr__(self) -> str:
        return f"Page(target={self._target_id!r}, closed={self._closed})"

    @property
    def target_id(self) -> str:
        return self._target_id

    def get_by_role(self, role: str, *, name: str | None = None, exact: bool = False) -> Locator:
        return Locator(self, Query(role=role, name=name, exact=exact))

    def get_by_text(self, text: str, *, exact: bool = False) -> Locator:
        return Locator(self, Query(text=text, exact=exact))

    def locator(self, css: str) -> Locator:
        return Locator(self, Query(css=css))

    async def find(
        self,
        *,
        role: str | None = None,
        name: str | None = None,
        text: str | None = None,
        css: str | None = None,
    ) -> Match:
        """Resolve the best of several queries and report which one won."""

        candidates: list[tuple[float, str, Locator]] = []
        if role is not None:
            candidates.append((1.0, "role", Locator(self, Query(role=role, name=name))))
        if text is not None:
            candidates.append((0.85, "text", Locator(self, Query(text=text))))
        if css is not None:
            candidates.append((0.6, "css", Locator(self, Query(css=css))))
        if not candidates:
            raise LocatorError("find needs at least one query")
        found: list[Match] = []
        for score, strategy, locator in candidates:
            nodes = await locator._resolve()
            if len(nodes) > 1:
                raise LocatorError(
                    "a query matched more than one node",
                    context={"strategy": strategy},
                )
            if nodes:
                found.append(Match(nodes[0], strategy, score))
        if not found:
            raise LocatorError("no query matched")
        return max(found, key=lambda match: match.score)

    async def snapshot(self) -> Snapshot:
        return await observe(self)

    @property
    def human(self) -> HumanInput:
        """Pointer and keyboard input bound to this page."""

        if self._human is None:
            if self.input_backend == "x11":
                from ..human.x11 import X11Input

                self._human = X11Input(self._session)
            elif self.input_backend == "wayland":
                from ..human.wayland import WaylandInput

                self._human = WaylandInput(self._session)
            else:
                self._human = HumanInput(self._session)
        return self._human

    @property
    def closed(self) -> bool:
        return self._closed

    async def start(self) -> None:
        await self._session.send("Page.enable")
        if self.user_agent:
            params: dict[str, Any] = {"userAgent": self.user_agent}
            if self.user_agent_metadata:
                params["userAgentMetadata"] = self.user_agent_metadata
            await self._session.send("Emulation.setUserAgentOverride", params)
        await self._session.send(
            "Target.setAutoAttach",
            {"autoAttach": True, "waitForDebuggerOnStart": True, "flatten": True},
        )
        if self.injector is not None:
            await self.injector.apply(self._session)
        if self.identity is not None and self.host is not None:
            await apply_overrides(self._session, self.identity, self.host)

    async def goto(self, url: str, *, wait: str = "load", timeout: float = 30.0) -> None:
        """Navigate and wait for the requested lifecycle state."""

        if wait not in _WAIT_EVENTS and wait != "none":
            raise Unsupported(
                f"wait state {wait!r} is not implemented; use load, domcontentloaded or none",
                context={"state": wait},
            )
        waiter = self._wait_for_event(_WAIT_EVENTS[wait], timeout) if wait != "none" else None
        try:
            result = await self._session.send("Page.navigate", {"url": url}, timeout=timeout)
        except BaseException:
            if waiter is not None:
                waiter.cancel()
            raise
        error = result.get("errorText")
        if error:
            if waiter is not None:
                waiter.cancel()
            raise CdpError(
                f"navigation to {url} failed: {error}",
                data={"url": url, "errorText": error},
            )
        if waiter is not None:
            await waiter
        self._worlds.clear()
        self._frame_id = None

    async def evaluate(self, expression: str, *, timeout: float = 30.0) -> Any:
        """Evaluate an expression in the page's main world and return its value."""

        result = await self._session.send(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True, "awaitPromise": True},
            timeout=timeout,
        )
        details = result.get("exceptionDetails")
        if details:
            text = details.get("exception", {}).get("description") or details.get("text", "")
            raise CdpError(f"page evaluation failed: {text}", data=details)
        return result.get("result", {}).get("value")

    async def _isolated_world(self, frame_id: str | None = None) -> int:
        if frame_id is None:
            frame_id = await self._main_frame_id()
        if frame_id in self._worlds:
            return self._worlds[frame_id]
        created = await self._session.send(
            "Page.createIsolatedWorld",
            {"frameId": frame_id, "worldName": "zealium"},
        )
        context = int(created["executionContextId"])
        self._worlds[frame_id] = context
        return context

    async def _main_frame_id(self) -> str:
        if self._frame_id is None:
            tree = await self._session.send("Page.getFrameTree")
            self._frame_id = str(tree["frameTree"]["frame"]["id"])
        return self._frame_id

    async def frames(self) -> list[Frame]:
        """List every frame in the page, depth first."""

        tree = await self._session.send("Page.getFrameTree")
        frames: list[Frame] = []
        stack = [tree["frameTree"]]
        while stack:
            node = stack.pop()
            frame = node["frame"]
            frames.append(
                Frame(self, str(frame["id"]), str(frame.get("url", "")), str(frame.get("name", "")))
            )
            stack.extend(node.get("childFrames") or [])
        seen = {frame.id for frame in frames}
        reachable = {self._target_id}
        pending = True
        while pending:
            pending = False
            for frame_id, (session, parent, url, name) in self.frame_sessions.items():
                if frame_id in seen or parent not in reachable:
                    continue
                frames.append(Frame(self, frame_id, url, name, session=session))
                seen.add(frame_id)
                target = self.frame_target_ids.get(frame_id)
                if target:
                    reachable.add(target)
                pending = True
        return frames

    async def evaluate_isolated_on_session(
        self, session: Any, frame_id: str, expression: str
    ) -> Any:
        """Evaluate in an isolated world owned by an OOPIF session."""

        created = await session.send(
            "Page.createIsolatedWorld",
            {"frameId": frame_id, "worldName": "zealium"},
        )
        result = await session.send(
            "Runtime.evaluate",
            {
                "expression": expression,
                "contextId": int(created["executionContextId"]),
                "returnByValue": True,
                "awaitPromise": True,
            },
        )
        details = result.get("exceptionDetails")
        if details:
            text = details.get("exception", {}).get("description") or details.get("text", "")
            raise CdpError(f"frame evaluation failed: {text}", data=details)
        return result.get("result", {}).get("value")

    async def evaluate_handle_isolated_in_frame(
        self, frame_id: str, expression: str
    ) -> str | None:
        """Evaluate in a frame world and return an object handle."""

        context = await self._isolated_world(frame_id)
        result = await self._session.send(
            "Runtime.evaluate",
            {
                "expression": expression,
                "contextId": context,
                "returnByValue": False,
            },
        )
        return result.get("result", {}).get("objectId")

    async def evaluate_isolated_in_frame(self, frame_id: str, expression: str) -> Any:
        """Evaluate in an isolated world scoped to a specific frame."""

        for attempt in range(2):
            context = await self._isolated_world(frame_id)
            try:
                result = await self._session.send(
                    "Runtime.evaluate",
                    {
                        "expression": expression,
                        "contextId": context,
                        "returnByValue": True,
                        "awaitPromise": True,
                    },
                )
            except CdpError as exc:
                if attempt == 0 and "Cannot find context" in str(exc):
                    self._worlds.pop(frame_id, None)
                    continue
                raise
            details = result.get("exceptionDetails")
            if not details:
                return result.get("result", {}).get("value")
            text = details.get("exception", {}).get("description") or details.get("text", "")
            if attempt == 0 and "Cannot find context" in text:
                self._worlds.pop(frame_id, None)
                continue
            raise CdpError(f"frame evaluation failed: {text}", data=details)
        raise CdpError("frame evaluation failed after recreating the world")

    async def evaluate_handle_isolated(self, expression: str) -> str | None:
        """Evaluate in the main isolated world and return an object handle id."""

        context = await self._isolated_world()
        result = await self._session.send(
            "Runtime.evaluate",
            {"expression": expression, "contextId": context, "returnByValue": False},
        )
        return result.get("result", {}).get("objectId")

    async def set_input_files(self, ref: str, files: list[str]) -> None:
        """Point a file input at the given local paths."""

        object_id = await self.evaluate_handle_isolated(
            f"document.querySelector({json.dumps(ref)})"
        )
        if not object_id:
            raise LocatorError("file input did not resolve", context={"ref": ref})
        await self._session.send(
            "DOM.setFileInputFiles", {"files": files, "objectId": object_id}
        )

    async def evaluate_isolated(self, expression: str, *, timeout: float = 30.0) -> Any:
        """Evaluate in an isolated world, invisible to the page's main world."""

        for attempt in range(2):
            context = await self._isolated_world()
            result = await self._session.send(
                "Runtime.evaluate",
                {
                    "expression": expression,
                    "contextId": context,
                    "returnByValue": True,
                    "awaitPromise": True,
                },
                timeout=timeout,
            )
            details = result.get("exceptionDetails")
            if not details:
                return result.get("result", {}).get("value")
            message = str(details.get("exception", {}).get("description") or details.get("text", ""))
            if attempt == 0 and "Cannot find context" in message:
                self._worlds.clear()
                continue
            raise CdpError(f"isolated evaluation failed: {message}", data=details)
        raise CdpError("isolated evaluation failed after recreating the world")

    async def title(self) -> str:
        return str(await self.evaluate_isolated("document.title"))

    async def url(self) -> str:
        return str(await self.evaluate_isolated("document.location.href"))

    async def content(self) -> str:
        return str(await self.evaluate_isolated("document.documentElement.outerHTML"))

    async def start_har(self) -> HarRecorder:
        """Start recording this page's network requests into a HAR log."""

        if self._har is not None:
            raise ValueError("HAR recording is already running")
        recorder = HarRecorder(self._connection, self._session)
        await recorder.start()
        self._har = recorder
        return recorder

    async def stop_har(self) -> dict[str, Any]:
        """Stop recording and return the HAR 1.2 document."""

        if self._har is None:
            raise ValueError("HAR recording is not running")
        recorder = self._har
        self._har = None
        return await recorder.stop()

    async def ax_snapshot(self) -> list[dict[str, Any]]:
        """Return the raw accessibility nodes Chrome exposes for the page."""

        result = await self._session.send("Accessibility.getFullAXTree", {})
        return list(result.get("nodes") or [])

    async def screenshot(self, path: str | Path | None = None, *, full_page: bool = False) -> bytes:
        """Capture the viewport, optionally writing it to a file."""

        params: dict[str, Any] = {"format": "png"}
        if full_page:
            params["captureBeyondViewport"] = True
        result = await self._session.send("Page.captureScreenshot", params)
        data = base64.b64decode(result["data"])
        if path is not None:
            Path(path).write_bytes(data)
        return data

    async def cookies(self) -> list[dict[str, Any]]:
        result = await self._session.send("Network.getCookies", {})
        return list(result.get("cookies") or [])

    async def storage_state(self) -> dict[str, dict[str, str]]:
        state = await self.evaluate_isolated(
            "(() => ({local: {...localStorage}, session: {...sessionStorage}}))()"
        )
        return {"local": state.get("local", {}), "session": state.get("session", {})}

    async def restore_storage(
        self,
        *,
        cookies: list[dict[str, Any]] | None = None,
        local: dict[str, str] | None = None,
        session: dict[str, str] | None = None,
    ) -> None:
        if cookies:
            await self._session.send("Network.setCookies", {"cookies": cookies})
        if local or session:
            script = (
                "((localValues, sessionValues) => {"
                " for (const [key, value] of Object.entries(localValues))"
                "   localStorage.setItem(key, value);"
                " for (const [key, value] of Object.entries(sessionValues))"
                "   sessionStorage.setItem(key, value);"
                "}) (" + json.dumps(local or {}) + ", " + json.dumps(session or {}) + ")"
            )
            await self.evaluate_isolated(script)

    async def close(self, *, ignore: bool = False) -> None:
        """Close the target. ``ignore`` makes shutdown idempotent."""

        if self._closed:
            return
        self._closed = True
        try:
            await close_target(self._connection, self._target_id)
        except Exception:
            if not ignore:
                raise

    def _wait_for_event(self, method: str, timeout: float) -> asyncio.Task[None]:
        loop = asyncio.get_running_loop()
        future: asyncio.Future[None] = loop.create_future()

        def handler(message: dict[str, Any]) -> None:
            if message.get("sessionId") != self._session.session_id:
                return
            if not future.done():
                future.set_result(None)

        self._connection.add_listener(method, handler)

        async def wait() -> None:
            try:
                await asyncio.wait_for(future, timeout)
            except asyncio.TimeoutError as exc:
                raise CdpError(
                    f"timed out waiting for {method}",
                    data={"method": method, "timeout": timeout},
                ) from exc
            finally:
                self._connection.remove_listener(method, handler)

        return loop.create_task(wait())
