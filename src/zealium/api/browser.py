"""A browser process driven over a CDP pipe."""

from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..browser.launcher import Launcher
from ..browser.probe import probe_host
from ..browser.profile_store import ProfileLock
from ..browser.supervisor import stop_process
from ..cdp import targets
from ..cdp.connection import Connection
from ..cdp.session import Session
from ..errors import LaunchError, TargetClosed, Timeout
from ..identity.apply import apply_overrides
from ..identity.derive import resolve
from ..identity.facts import GeoFacts, HostFacts
from ..stealth.injector import Injector
from ..types import Capabilities, Identity, Policy, Profile
from .._version import __version__
from .page import Page


def _renderer_class(renderer: str | None) -> str:
    """Classify the observed renderer without changing it."""

    lowered = (renderer or "").lower()
    if not lowered:
        return "unknown"
    if any(name in lowered for name in ("swiftshader", "llvmpipe", "softpipe")):
        return "software"
    if "vulkan" in lowered:
        return "hardware-vulkan"
    if "opengl" in lowered or "angle (" in lowered:
        return "hardware-gl"
    return "unknown"


class Browser:
    """One browser process, one pipe, many pages."""

    def __init__(
        self,
        profile: Profile,
        launcher: Launcher,
        *,
        headless: bool = False,
        policy: Policy | None = None,
        geo: GeoFacts | None = None,
    ) -> None:
        self.profile = profile
        self.policy = policy
        self.geo = geo
        self.capabilities = Capabilities()
        self.version: dict[str, Any] = {}
        self.host: HostFacts | None = None
        self.identity: Identity | None = None
        self._launcher = launcher
        self._headless = headless
        self._lock = ProfileLock(profile)
        self._connection: Connection | None = None
        self._process: asyncio.subprocess.Process | None = None
        self._pages: list[Page] = []
        self._log_path = None
        self._relay = None
        self.injector = Injector()
        self.user_agent: str | None = None
        self.user_agent_metadata: dict | None = None
        self.branded = False
        self.renderer_class = "unknown"
        self.workers: list[Session] = []
        self.frame_sessions: dict[str, tuple[Session, str, str, str]] = {}
        self.frame_targets: dict[str, str] = {}
        self.frame_target_ids: dict[str, str] = {}
        self.input_backend = "cdp"
        self._download_path: Path | None = None
        self._download_seen: set[str] = set()

    def __repr__(self) -> str:
        return f"Browser(profile={self.profile.name!r}, version={self.version.get('product', '?')})"

    @property
    def pid(self) -> int | None:
        """Process id of the browser, or None before launch."""

        return self._process.pid if self._process is not None else None

    async def start(self) -> "Browser":
        """Launch the browser, handshake, probe the host and resolve identity."""

        self._lock.acquire()
        try:
            launched = await self._launcher.launch(self.profile, headless=self._headless)
            self._process = launched.process
            self._log_path = launched.log_path
            self._relay = launched.relay
            self.branded = launched.branded
            self._connection = Connection(launched.transport)
            launched.transport.start(
                self._connection.receive,
                self._connection.closed_by_transport,
            )
            self._connection.add_listener("Target.attachedToTarget", self._on_attached)
            self._connection.add_listener("Target.detachedFromTarget", self._on_detached)
            self._connection.add_listener("Page.javascriptDialogOpening", self._on_dialog)
            try:
                self.version = await self._connection.send("Browser.getVersion", timeout=15.0)
                self.host = await probe_host(self._connection)
            except BaseException as exc:
                await self._shutdown()
                detail = _log_tail(self._log_path)
                raise LaunchError(
                    f"the browser failed during startup: {detail[-600:]}",
                    context={
                        "cause": str(exc),
                        "stderr": detail,
                    },
                ) from exc
            self.renderer_class = _renderer_class(
                self.host.gpu_renderer if self.host else None
            )
            if self._headless:
                agent = str(self.version.get("userAgent", ""))
                if "HeadlessChrome" in agent:
                    agent = agent.replace("HeadlessChrome", "Chrome")
                if agent:
                    self.user_agent = agent
                    product = str(self.version.get("product", "Chrome"))
                    full = product.split("/")[-1]
                    major = full.split(".")[0]
                    brands = [{"brand": "Chromium", "version": major}]
                    full_list = [{"brand": "Chromium", "version": full}]
                    if self.branded:
                        brands.append({"brand": "Google Chrome", "version": major})
                        full_list.append({"brand": "Google Chrome", "version": full})
                    brands.append({"brand": "Not.A/Brand", "version": "24"})
                    full_list.append({"brand": "Not.A/Brand", "version": "24.0.0.0"})
                    self.user_agent_metadata = {
                        "brands": brands,
                        "fullVersionList": full_list,
                        "fullVersion": full,
                        "platform": "Linux",
                        "platformVersion": "",
                        "architecture": "x86",
                        "model": "",
                        "mobile": False,
                        "bitness": "64",
                        "wow64": False,
                    }
            self.identity = resolve(
                self.profile.name,
                self.profile.identity,
                self.host,
                self.geo,
            )
        except BaseException:
            await self._shutdown()
            raise
        self.capabilities = Capabilities(
            transport="pipe",
            headful=not self._headless,
            gpu_renderer=self.host.gpu_renderer if self.host else None,
            renderer_class=self.renderer_class,
            chrome_version=str(self.version.get("product", "")),
            persistent=self.profile.persistent,
        )
        return self

    async def _on_attached(self, message: dict[str, Any]) -> None:
        """Inject into a child target and release it from the debugger pause."""

        params = message.get("params") or {}
        session_id = params.get("sessionId")
        info = params.get("targetInfo") or {}
        if not session_id or self._connection is None:
            return
        session = Session(self._connection, str(session_id), str(info.get("targetId", "")))
        kind = str(info.get("type", ""))
        try:
            if kind in ("worker", "service_worker", "shared_worker"):
                for patch in self.injector.patches:
                    await session.send(
                        "Runtime.evaluate",
                        {"expression": patch.source, "returnByValue": True},
                    )
                self.workers.append(session)
            elif kind == "iframe":
                for patch in self.injector.patches:
                    await session.send(
                        "Page.addScriptToEvaluateOnNewDocument",
                        {"source": patch.source},
                    )
                await self._apply_session_identity(session)
                await session.send(
                    "Target.setAutoAttach",
                    {"autoAttach": True, "waitForDebuggerOnStart": True, "flatten": True},
                )
                tree = await session.send("Page.getFrameTree")
                frame = tree["frameTree"]["frame"]
                parent = str(info.get("parentId") or info.get("parentFrameId") or "")
                frame_id = str(frame["id"])
                target_id = str(info.get("targetId", ""))
                self.frame_sessions[frame_id] = (
                    session,
                    parent,
                    str(frame.get("url", "")),
                    str(frame.get("name", "")),
                )
                self.frame_targets[target_id] = frame_id
                self.frame_target_ids[frame_id] = target_id
        except Exception:
            pass
        finally:
            try:
                await session.send("Runtime.runIfWaitingForDebugger")
            except Exception:
                pass

    async def _apply_session_identity(self, session: Session) -> None:
        """Apply user agent and identity overrides to a child frame session."""

        try:
            if self.user_agent:
                params: dict[str, Any] = {"userAgent": self.user_agent}
                if self.user_agent_metadata:
                    params["userAgentMetadata"] = self.user_agent_metadata
                await session.send("Emulation.setUserAgentOverride", params)
            if self.identity is not None and self.host is not None:
                await apply_overrides(session, self.identity, self.host)
        except Exception:
            return

    async def _on_dialog(self, message: dict[str, Any]) -> None:
        """Dismiss any JavaScript dialog so a page cannot hang the session."""

        if self._connection is None:
            return
        try:
            await self._connection.send(
                "Page.handleJavaScriptDialog",
                {"accept": False},
                session_id=message.get("sessionId"),
            )
        except Exception:
            return

    async def _on_detached(self, message: dict[str, Any]) -> None:
        """Forget worker sessions that have detached."""

        session_id = (message.get("params") or {}).get("sessionId")
        if not session_id:
            return
        self.workers = [
            worker for worker in self.workers if worker.session_id != session_id
        ]
        for frame_id, (session, _parent, _url, _name) in list(self.frame_sessions.items()):
            if session.session_id != session_id:
                continue
            target_id = self.frame_target_ids.pop(frame_id, None)
            if target_id is not None:
                self.frame_targets.pop(target_id, None)
            self.frame_sessions.pop(frame_id, None)

    async def set_download_path(self, path: str | Path) -> None:
        """Allow downloads and send them to a directory."""

        destination = Path(path).expanduser()
        destination.mkdir(parents=True, exist_ok=True)
        self._download_path = destination
        self._download_seen = {item.name for item in destination.iterdir() if item.is_file()}
        await self._require_connection().send(
            "Browser.setDownloadBehavior",
            {
                "behavior": "allow",
                "downloadPath": str(destination),
                "eventsEnabled": True,
            },
        )

    async def wait_for_download(self, *, timeout: float = 10.0) -> Path:
        """Wait for a completed file in the download directory."""

        if self._download_path is None:
            raise Timeout("set_download_path() was not called")
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            files = [
                item
                for item in self._download_path.iterdir()
                if item.is_file()
                and not item.name.endswith(".crdownload")
                and item.name not in self._download_seen
            ]
            if files:
                await asyncio.sleep(0.2)
                return max(files, key=lambda item: item.stat().st_mtime)
            await asyncio.sleep(0.1)
        raise Timeout("no completed download appeared", context={"path": str(self._download_path)})

    async def new_page(self, url: str | None = None, *, wait: str = "load") -> Page:
        """Create a target, attach a session and return the page."""

        connection = self._require_connection()
        target_id = await targets.create_target(connection)
        session = await targets.attach(connection, target_id)
        page = Page(connection, session, target_id)
        page.policy = self.policy
        page.identity = self.identity
        page.host = self.host
        page.injector = self.injector
        page.frame_sessions = self.frame_sessions
        page.frame_target_ids = self.frame_target_ids
        page.user_agent = self.user_agent
        page.user_agent_metadata = self.user_agent_metadata
        page.input_backend = self.input_backend
        await page.start()
        self._pages.append(page)
        if url is not None:
            await page.goto(url, wait=wait)
        return page

    @property
    def pages(self) -> tuple[Page, ...]:
        return tuple(page for page in self._pages if not page.closed)

    async def close(self) -> None:
        for page in list(self._pages):
            await page.close(ignore=True)
        connection = self._connection
        process = self._process
        graceful = False
        if connection is not None and not connection.closed:
            try:
                await connection.send("Browser.close", timeout=5.0)
                graceful = True
            except Exception:
                graceful = False
            if process is not None:
                try:
                    await asyncio.wait_for(process.wait(), 10.0)
                except asyncio.TimeoutError:
                    graceful = False
        self._write_meta("graceful" if graceful else "forced")
        await self._shutdown()

    def _write_meta(self, close_kind: str) -> None:
        """Record profile lifecycle facts atomically; never raise."""

        path = self.profile.meta_path
        data: dict[str, Any] = {}
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, json.JSONDecodeError):
            data = {}
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        data.setdefault("created_at", now)
        data.update(
            {
                "last_used_at": now,
                "last_close": close_kind,
                "engine_version": __version__,
                "renderer": self.host.gpu_renderer if self.host else None,
            }
        )
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            temporary.chmod(0o600)
            temporary.replace(path)
        except OSError:
            return

    async def _shutdown(self) -> None:
        connection = self._connection
        self._connection = None
        if connection is not None:
            await connection.close()
        process = self._process
        self._process = None
        if process is not None:
            await stop_process(process)
        relay = self._relay
        self._relay = None
        if relay is not None:
            await relay.close()
        self._lock.release()

    def _require_connection(self) -> Connection:
        if self._connection is None or self._connection.closed:
            raise TargetClosed("browser is not running")
        return self._connection

    async def __aenter__(self) -> "Browser":
        if self._connection is None:
            await self.start()
        return self

    async def __aexit__(self, exc_type: object, exc: object, traceback: object) -> None:
        await self.close()

    @classmethod
    async def open(
        cls,
        profile: Profile,
        launcher: Launcher,
        *,
        headless: bool = False,
        policy: Policy | None = None,
        geo: GeoFacts | None = None,
    ) -> "Browser":
        """Construct and start a browser in one call."""

        browser = cls(profile, launcher, headless=headless, policy=policy, geo=geo)
        return await browser.start()


def _log_tail(path, limit: int = 2000) -> str:
    """Return the last bytes of the browser log, or an empty string."""

    if path is None:
        return ""
    try:
        data = path.read_bytes()[-limit:]
    except OSError:
        return ""
    return data.decode("utf-8", "replace")
