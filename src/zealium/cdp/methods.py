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

ALLOWED_PREFIXES: tuple[str, ...] = (
    "Browser.",
    "Target.",
    "Page.",
    "Network.",
    "Emulation.",
    "Input.",
    "DOM.",
    "DOMSnapshot.",
    "Accessibility.",
    "Storage.",
    "Runtime.",
    "Fetch.",
)


def is_allowed(method: str) -> bool:
    """Return True when the method may be sent over the control connection."""

    if method in FORBIDDEN:
        return False
    if method.startswith(FORBIDDEN_PREFIXES):
        return False
    return method.startswith(ALLOWED_PREFIXES)


def check(method: str) -> None:
    """Raise ForbiddenCommand unless the method is on the allowlist."""

    if not is_allowed(method):
        raise ForbiddenCommand(
            f"CDP method {method} is not permitted by the engine",
            context={"method": method},
        )
