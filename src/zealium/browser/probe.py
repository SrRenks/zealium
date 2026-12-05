"""Read the facts the identity must agree with, from the running browser.

The probe runs on a throwaway target before any profile page exists. It reads
only values a page can read, so the engine derives from what a site would see,
not from the operating system's opinion.
"""

from __future__ import annotations

from typing import Any

from ..cdp import targets
from ..cdp.connection import Connection
from ..errors import LaunchError
from ..identity.facts import HostFacts

PROBE_SCRIPT = r"""
(() => {
  const ua = navigator.userAgent;
  const match = ua.match(/Chrome\/(\d+)/);
  let vendor = null;
  let renderer = null;
  try {
    const canvas = document.createElement('canvas');
    const gl = canvas.getContext('webgl');
    if (gl) {
      const extension = gl.getExtension('WEBGL_debug_renderer_info');
      if (extension) {
        vendor = gl.getParameter(extension.UNMASKED_VENDOR_WEBGL);
        renderer = gl.getParameter(extension.UNMASKED_RENDERER_WEBGL);
      }
    }
  } catch (error) {
    vendor = null;
    renderer = null;
  }
  return {
    user_agent: ua,
    chrome_major: match ? Number(match[1]) : 0,
    platform: navigator.platform,
    language: navigator.language,
    languages: Array.from(navigator.languages || []),
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    webgl_vendor: vendor,
    webgl_renderer: renderer,
    headless_hint: /Headless/.test(ua)
  };
})()
"""


async def probe_host(connection: Connection) -> HostFacts:
    """Open a throwaway target, read the facts, close the target."""

    target_id = await targets.create_target(connection)
    session = await targets.attach(connection, target_id)
    try:
        result = await session.send(
            "Runtime.evaluate",
            {"expression": PROBE_SCRIPT, "returnByValue": True},
        )
        raw = result.get("result", {}).get("value")
    finally:
        await targets.close_target(connection, target_id)
    if not isinstance(raw, dict):
        raise LaunchError("browser probe returned no facts")
    return parse_probe(raw)


def parse_probe(raw: dict[str, Any]) -> HostFacts:
    """Turn the probe response into host facts."""

    platform = str(raw.get("platform") or "")
    operating_system = _operating_system(platform)
    user_agent = str(raw.get("user_agent") or "")
    chrome_major = int(raw.get("chrome_major") or 0)
    if chrome_major <= 0:
        raise LaunchError("browser probe could not read the Chrome major version")
    language = str(raw.get("language") or "en-US")
    languages = tuple(str(item) for item in (raw.get("languages") or [language]))
    return HostFacts(
        os=operating_system,
        arch=_architecture(user_agent),
        chrome_major=chrome_major,
        timezone=str(raw.get("timezone") or "UTC"),
        locale=language,
        languages=languages,
        headless=bool(raw.get("headless_hint")) or "Headless" in user_agent,
        gpu_renderer=raw.get("webgl_renderer"),
    )


def _operating_system(platform: str) -> str:
    if platform.startswith("Win"):
        return "windows"
    if platform == "MacIntel":
        return "macos"
    if platform.startswith("Linux"):
        return "linux"
    raise LaunchError(
        f"unsupported platform reported by the browser: {platform!r}",
        context={"platform": platform},
    )


def _architecture(user_agent: str) -> str:
    lowered = user_agent.lower()
    if "aarch64" in lowered or "arm64" in lowered:
        return "arm64"
    return "x86_64"
