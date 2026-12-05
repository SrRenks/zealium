"""Browser flags the engine is allowed to pass.

The list is deliberately short and close to a stock launch. Flags that change
how Chrome identifies itself, or that automation tools habitually add, are
refused: they are detectable and they alter behaviour the profile claims to have.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..errors import ForbiddenFlag

ALLOWED: frozenset[str] = frozenset(
    {
        "remote-debugging-pipe",
        "remote-debugging-io-pipes",
        "remote-debugging-port",
        "user-data-dir",
        "no-first-run",
        "no-default-browser-check",
        "disable-blink-features",
        "force-webrtc-ip-handling-policy",
        "lang",
        "accept-lang",
        "window-size",
        "proxy-server",
        "headless",
    }
)

FORBIDDEN: frozenset[str] = frozenset(
    {
        "enable-automation",
        "disable-extensions",
        "start-maximized",
        "disable-component-update",
        "disable-background-networking",
    }
)


@dataclass(frozen=True, slots=True)
class LaunchOptions:
    """Inputs that shape the command line for one launch."""

    user_data_dir: Path
    proxy: str | None = None
    lang: str | None = None
    accept_lang: str | None = None
    window_size: str | None = None
    headless: bool = False
    debug_port: int | None = None


def build_flags(executable: str, options: LaunchOptions) -> list[str]:
    """Build the browser command line and validate it."""

    flags = [
        executable,
        "--remote-debugging-pipe",
        f"--user-data-dir={options.user_data_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-blink-features=AutomationControlled",
        "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
    ]
    if options.lang:
        flags.append(f"--lang={options.lang}")
    if options.accept_lang:
        flags.append(f"--accept-lang={options.accept_lang}")
    if options.window_size:
        flags.append(f"--window-size={options.window_size}")
    if options.proxy:
        flags.append(f"--proxy-server={options.proxy}")
    if options.headless:
        flags.append("--headless=new")
    if options.debug_port:
        flags.append(f"--remote-debugging-port={options.debug_port}")
    validate(flags)
    return flags


def validate(flags: list[str]) -> None:
    """Reject any flag outside the allowlist."""

    for flag in flags[1:]:
        if not flag.startswith("--"):
            raise ForbiddenFlag(f"unexpected browser argument: {flag}")
        name = flag[2:].split("=", 1)[0]
        if name in FORBIDDEN:
            raise ForbiddenFlag(f"browser flag {name} is forbidden by the engine")
        if name not in ALLOWED:
            raise ForbiddenFlag(f"browser flag {name} is not on the allowlist")
