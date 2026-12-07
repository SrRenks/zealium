"""Start a browser with a pipe transport and a profile directory."""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess
from dataclasses import replace
import sys
from dataclasses import dataclass
from pathlib import Path

from ..cdp.pipe import PipeTransport
from ..errors import LaunchError, Unsupported
from ..network.relay import ProxyRelay
from ..types import Profile, ProxySpec
from .flags import LaunchOptions, build_flags

_CHROME_NAMES = (
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
    "microsoft-edge",
    "microsoft-edge-stable",
)


@dataclass(slots=True)
class Launched:
    """A running browser process, its CDP transport and its stderr log."""

    process: asyncio.subprocess.Process
    transport: PipeTransport
    profile: Profile
    log_path: Path | None = None
    relay: ProxyRelay | None = None
    branded: bool = False


class Launcher:
    """Resolve a browser binary, build a stock-like command line, spawn it."""

    def __init__(self, executable: str | None = None) -> None:
        self._executable = executable

    async def launch(self, profile: Profile, *, headless: bool = False) -> Launched:
        _ensure_supported_platform()
        executable = resolve_executable(self._executable)
        _ensure_profile_dirs(profile)
        relay: ProxyRelay | None = None
        proxy = _proxy_spec(profile)
        if proxy is not None:
            relay = await ProxyRelay(proxy).start()
        options = _launch_options(profile, headless, relay, executable)
        flags = build_flags(executable, options)
        log_path = profile.path / "browser.log"
        stderr_file = open(log_path, "ab")
        try:
            transport = await PipeTransport.spawn(flags, stderr=stderr_file)
        except OSError as exc:
            if relay is not None:
                await relay.close()
            raise LaunchError(
                "the browser process could not be started",
                context={"executable": executable, "error": str(exc)},
            ) from exc
        finally:
            stderr_file.close()
        return Launched(
            process=transport.process,
            transport=transport,
            profile=profile,
            log_path=log_path,
            relay=relay,
            branded=options.branded,
        )


def resolve_executable(override: str | None = None) -> str:
    """Find Chrome or Edge, preferring an explicit path."""

    for candidate in _candidates(override):
        if candidate and Path(candidate).is_file():
            return str(candidate)
    raise LaunchError(
        "Chrome or Edge was not found; set ZEALIUM_CHROME to the browser binary",
        context={"override": override},
    )


def _candidates(override: str | None) -> list[str | None]:
    candidates: list[str | None] = [override, os.environ.get("ZEALIUM_CHROME")]
    if os.name == "nt":
        roots = [os.environ.get("PROGRAMFILES"), os.environ.get("LOCALAPPDATA")]
        for root in roots:
            if not root:
                continue
            candidates.append(os.path.join(root, "Google", "Chrome", "Application", "chrome.exe"))
            candidates.append(os.path.join(root, "Microsoft", "Edge", "Application", "msedge.exe"))
    elif sys.platform == "darwin":
        candidates.append("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        candidates.append("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")
    for name in _CHROME_NAMES:
        candidates.append(shutil.which(name))
    return candidates


def _version_text(executable: str) -> str | None:
    """Return the binary's version output, or None when it cannot be read."""

    try:
        result = subprocess.run(
            [executable, "--version"], capture_output=True, text=True, timeout=5
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return (result.stdout or "") + (result.stderr or "")


def _user_agent_from_version(text: str | None) -> str | None:
    """Build a browser-wide UA so pages, workers and service workers agree."""

    match = re.search(r"(\d+\.\d+\.\d+\.\d+)", text or "")
    if not match:
        return None
    return (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        f"(KHTML, like Gecko) Chrome/{match.group(1)} Safari/537.36"
    )


def _branded_from_version(text: str | None) -> bool:
    """True when the binary is branded Google Chrome, not Chrome for Testing."""

    lowered = (text or "").lower()
    if "for testing" in lowered:
        return False
    return "google chrome" in lowered


def _launch_options(
    profile: Profile, headless: bool, relay: ProxyRelay | None, executable: str
) -> LaunchOptions:
    identity = profile.identity
    options = LaunchOptions(
        user_data_dir=profile.user_data_dir,
        proxy=relay.url if relay is not None else None,
        lang=identity.locale,
        accept_lang=_accept_language(identity.languages, identity.locale),
        headless=headless,
    )
    if headless:
        version_text = _version_text(executable)
        options = replace(
            options,
            window_size="1360,740",
            screen_info="{0,0 1366x768 devicePixelRatio=1 workAreaBottom=40}",
            user_agent=_user_agent_from_version(version_text),
            branded=_branded_from_version(version_text),
        )
    return options


def _proxy_spec(profile: Profile) -> ProxySpec | None:
    proxy = profile.identity.proxy
    if proxy is None:
        return None
    if isinstance(proxy, ProxySpec):
        return proxy
    return ProxySpec(url=str(proxy))


def _ensure_supported_platform() -> None:
    if sys.platform.startswith("linux"):
        return
    if os.environ.get("ZEALIUM_ALLOW_UNSUPPORTED_OS") == "1":
        return
    raise Unsupported(
        "Zealium 1.0 supports Linux only",
        context={"platform": sys.platform},
    )


def _accept_language(languages: tuple[str, ...], locale: str | None) -> str | None:
    if languages:
        return ",".join(languages)
    return locale


def _ensure_profile_dirs(profile: Profile) -> None:
    profile.user_data_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        profile.path.chmod(0o700)
