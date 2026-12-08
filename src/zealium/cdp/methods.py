"""The CDP methods this engine is allowed to send.

The list is short on purpose. Domains that make automation observable to page
JavaScript are refused at the connection layer, so a bug elsewhere in the engine
cannot enable them by accident.
"""

from __future__ import annotations

from ..errors import ForbiddenCommand

FORBIDDEN: frozenset[str] = frozenset(
    {
        "Runtime.enable",
        "Console.enable",
        "Debugger.enable",
        "Log.enable",
        "Runtime.addBinding",
        "Runtime.compileScript",
        "Runtime.getProperties",
        "Runtime.setAsyncCallStackDepth",
        "Runtime.discardConsoleEntries",
        "Fetch.enable",
        "Network.setExtraHTTPHeaders",
    }
)

FORBIDDEN_PREFIXES: tuple[str, ...] = (
    "Debugger.",
    "HeapProfiler.",
    "Profiler.",
    "Log.",
)

ALLOWED: frozenset[str] = frozenset(
    {
        "Browser.close",
        "Browser.getVersion",
        "Browser.setDownloadBehavior",
        "Accessibility.getFullAXTree",
        "DOM.getBoxModel",
        "DOM.getFrameOwner",
        "DOM.setFileInputFiles",
        "Emulation.setLocaleOverride",
        "Emulation.setTimezoneOverride",
        "Emulation.setUserAgentOverride",
        "Input.dispatchKeyEvent",
        "Input.dispatchMouseEvent",
        "Input.insertText",
        "Network.enable",
        "Network.disable",
        "Network.getCookies",
        "Network.setCookies",
        "Page.addScriptToEvaluateOnNewDocument",
        "Page.captureScreenshot",
        "Page.createIsolatedWorld",
        "Page.enable",
        "Page.getFrameTree",
        "Page.handleJavaScriptDialog",
        "Page.navigate",
        "Runtime.evaluate",
        "Runtime.runIfWaitingForDebugger",
        "Target.attachToTarget",
        "Target.closeTarget",
        "Target.createTarget",
        "Target.setAutoAttach",
    }
)

_SESSIONLESS = ("Browser.", "Target.")


def is_allowed(method: str) -> bool:
    """Return True when the method may be sent over the control connection."""

    if method in FORBIDDEN:
        return False
    if method.startswith(FORBIDDEN_PREFIXES):
        return False
    return method in ALLOWED


def check(method: str, session_id: str | None = None) -> None:
    """Reject a method outside the exact allowlist or with the wrong session."""

    if not is_allowed(method):
        raise ForbiddenCommand(f"CDP method {method} is not allowed")
    if method.startswith("Browser.") and session_id:
        raise ForbiddenCommand(f"browser-level CDP method {method} must not carry a session")
    if not method.startswith(_SESSIONLESS) and not session_id:
        raise ForbiddenCommand(f"CDP method {method} requires a session id")

