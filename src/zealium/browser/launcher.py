"""Start a browser with a pipe transport and a profile directory."""

from __future__ import annotations

import asyncio
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from ..cdp.pipe import PipeTransport
from ..errors import LaunchError, Unsupported
from ..types import Profile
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
    """A running browser process and its CDP transport."""

    process: asyncio.subprocess.Process
    transport: PipeTransport
    profile: Profile


class Launcher:
    """Resolve a browser binary, build a stock-like command line, spawn it."""

    def __init__(self, executable: str | None = None) -> None:
        self._executable = executable

    async def launch(self, profile: Profile, *, headless: bool = False) -> Launched:
        executable = resolve_executable(self._executable)
        _ensure_profile_dirs(profile)
        options = _launch_options(profile, headless)
        flags = build_flags(executable, options)
        try:
            transport = await PipeTransport.spawn(flags)
        except OSError as exc:
            raise LaunchError(
                "the browser process could not be started",
                context={"executable": executable, "error": str(exc)},
            ) from exc
        return Launched(process=transport.process, transport=transport, profile=profile)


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


def _launch_options(profile: Profile, headless: bool) -> LaunchOptions:
    identity = profile.identity
    if identity.proxy is not None:
        raise Unsupported(
            "proxy support lands with the network layer; this build refuses to run direct",
            context={"profile": profile.name},
        )
    return LaunchOptions(
        user_data_dir=profile.user_data_dir,
        lang=identity.locale,
        accept_lang=_accept_language(identity.languages, identity.locale),
        headless=headless,
    )


def _accept_language(languages: tuple[str, ...], locale: str | None) -> str | None:
    if languages:
        return ",".join(languages)
    return locale


def _ensure_profile_dirs(profile: Profile) -> None:
    profile.user_data_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        profile.path.chmod(0o700)
