"""Browser flags the engine is allowed to pass.

The list is deliberately short and close to a stock launch. Flags that change
how Chrome identifies itself, or that automation tools habitually add, are
refused: they are detectable and they alter behaviour the profile claims to have.
"""

from __future__ import annotations

import os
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
        "webrtc-ip-handling-policy",
        "lang",
        "accept-lang",
        "window-size",
        "screen-info",
        "user-agent",
        "enable-gpu",
        "use-angle",
        "proxy-server",
        "headless",
        "disable-dev-shm-usage",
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
    screen_size: str | None = None
    screen_info: str | None = None
    user_agent: str | None = None
    branded: bool = False
    headless: bool = False
    debug_port: int | None = None


def _gpu_available() -> bool:
    """True when a DRM device and a Vulkan driver are present."""

    icd = Path("/usr/share/vulkan/icd.d")
    return os.path.exists("/dev/dri") and icd.is_dir() and any(icd.glob("*.json"))


def _identity_flags(options: LaunchOptions) -> list[str]:
    flags: list[str] = []
    if options.lang:
        flags.append(f"--lang={options.lang}")
    if options.accept_lang:
        flags.append(f"--accept-lang={options.accept_lang}")
    if options.window_size:
        flags.append(f"--window-size={options.window_size}")
    if options.screen_info:
        flags.append(f"--screen-info={options.screen_info}")
    elif options.screen_size:
        flags.append(f"--screen-info={{0,0 {options.screen_size}}}")
    if options.user_agent:
        flags.append(f"--user-agent={options.user_agent}")
    return flags


def build_flags(executable: str, options: LaunchOptions) -> list[str]:
    """Build the browser command line and validate it."""

    if options.debug_port:
        raise ForbiddenFlag("debug_port would create a second control channel")
    flags = [
        executable,
        "--remote-debugging-pipe",
        f"--user-data-dir={options.user_data_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-blink-features=AutomationControlled",
        "--webrtc-ip-handling-policy=disable_non_proxied_udp",
    ]
    flags.extend(_identity_flags(options))
    if options.proxy:
        flags.append(f"--proxy-server={options.proxy}")
    if options.headless:
        flags.append("--headless=new")
        if _gpu_available():
            flags.extend(["--enable-gpu", "--use-angle=vulkan"])
    if options.debug_port:
        flags.append(f"--remote-debugging-port={options.debug_port}")
    if _shm_is_small():
        flags.append("--disable-dev-shm-usage")
    validate(flags)
    return flags


def _shm_is_small() -> bool:
    """Containers often ship 64 MB of /dev/shm; Chrome needs more than that."""

    if not os.path.isdir("/dev/shm"):
        return True
    try:
        stats = os.statvfs("/dev/shm")
    except OSError:
        return True
    return stats.f_blocks * stats.f_frsize < 256 * 1024 * 1024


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
