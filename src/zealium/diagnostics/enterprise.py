"""A loopback enterprise scenario checker.

The page runs the same class of checks a passive enterprise detector uses:
webdriver flags, automation globals, headless markers, WebGL renderer, plugin
and language consistency, timezone and locale, and ICE candidates. It is a
local fixture, not a vendor score.
"""

from __future__ import annotations

import asyncio

CHECKS_SCRIPT = r"""
(async () => {
  const canvas = document.createElement('canvas');
  canvas.width = 200; canvas.height = 40;
  const context = canvas.getContext('2d');
  context.textBaseline = 'top'; context.font = '14px Arial';
  context.fillStyle = '#123456'; context.fillText('zealium enterprise', 2, 2);
  const glCanvas = document.createElement('canvas');
  const gl = glCanvas.getContext('webgl');
  let renderer = null;
  if (gl) {
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    renderer = ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
  }
  const driverGlobals = ['__webdriver_evaluate', '__selenium_evaluate', '__fxdriver_evaluate',
    '__driver_evaluate', '__webdriver_script_function', 'domAutomation', 'domAutomationController']
    .filter((key) => key in window);
  const webrtc = await new Promise((resolve) => {
    let count = 0;
    try {
      const pc = new RTCPeerConnection({ iceServers: [] });
      pc.onicecandidate = (event) => { if (event.candidate) count += 1; };
      pc.createDataChannel('x');
      pc.createOffer().then((offer) => pc.setLocalDescription(offer));
      setTimeout(() => { try { pc.close(); } catch (error) {} resolve(count); }, 1500);
    } catch (error) { resolve(-1); }
  });
  const resolved = Intl.DateTimeFormat().resolvedOptions();
  return {
    webdriver: navigator.webdriver === true,
    userAgent: navigator.userAgent,
    headlessUA: /HeadlessChrome/i.test(navigator.userAgent),
    chrome: typeof window.chrome,
    plugins: navigator.plugins.length,
    languages: Array.from(navigator.languages || []),
    language: navigator.language,
    timezone: resolved.timeZone,
    locale: resolved.locale,
    offset: new Date().getTimezoneOffset(),
    renderer: renderer,
    driverGlobals: driverGlobals,
    webrtc: webrtc,
    screen: [screen.width, screen.height],
    avail: [screen.availWidth, screen.availHeight],
    window: [innerWidth, innerHeight],
    outer: [outerWidth, outerHeight],
    anyPointer: [
      matchMedia('(any-pointer: fine)').matches,
      matchMedia('(any-pointer: coarse)').matches,
      matchMedia('(any-pointer: none)').matches,
    ],
    dpr: devicePixelRatio,
    hardwareConcurrency: navigator.hardwareConcurrency,
    pdfViewer: navigator.pdfViewerEnabled,
  };
})()
"""


def evaluate_checks(data: dict) -> dict:
    """Turn a raw signal payload into pass/fail checks and a score."""

    checks: list[dict] = []

    def add(name: str, ok: bool, detail: object) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    add("webdriver", data.get("webdriver") is not True, data.get("webdriver"))
    add("chrome_object", data.get("chrome") == "object", data.get("chrome"))
    add("plugins", int(data.get("plugins", 0)) > 0, data.get("plugins"))
    add("headless_ua", data.get("headlessUA") is not True, data.get("headlessUA"))
    add("automation_globals", not data.get("driverGlobals"), data.get("driverGlobals"))
    renderer = str(data.get("renderer") or "")
    add(
        "webgl_renderer",
        bool(renderer) and "swiftshader" not in renderer.lower(),
        renderer,
    )
    add("webrtc_candidates", data.get("webrtc") == 0, data.get("webrtc"))
    languages = data.get("languages") or []
    add(
        "language_consistency",
        bool(languages) and data.get("language") in languages,
        {"language": data.get("language"), "languages": languages},
    )
    add("timezone", bool(data.get("timezone")), data.get("timezone"))
    add("locale", bool(data.get("locale")), data.get("locale"))
    add("dpr", float(data.get("dpr") or 0) > 0, data.get("dpr"))
    add(
        "hardware_concurrency",
        int(data.get("hardwareConcurrency") or 0) > 0,
        data.get("hardwareConcurrency"),
    )
    pointer = data.get("anyPointer") or [False, False, True]
    add("pointer", bool(pointer[0]) or bool(pointer[1]), pointer)
    screen = data.get("screen") or [0, 0]
    avail = data.get("avail") or screen
    add("taskbar", int(avail[1]) < int(screen[1]), {"screen": screen, "avail": avail})
    passed = sum(1 for check in checks if check["ok"])
    return {
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "score": round(passed / len(checks), 3),
        "screen": data.get("screen"),
        "window": data.get("window"),
        "pdf_viewer": data.get("pdfViewer"),
    }


async def run_enterprise(page) -> dict:
    """Run the scenario checks against a page and return the verdict."""

    data = await page.evaluate(CHECKS_SCRIPT)
    if not isinstance(data, dict):
        raise ValueError("scenario script returned no payload")
    return evaluate_checks(data)


class EnterpriseSite:
    """A loopback page for the scenario checks."""

    def __init__(self, body: bytes | None = None) -> None:
        self._body = body or b"<!doctype html><html><body><h1>enterprise</h1></body></html>"
        self._server: asyncio.AbstractServer | None = None
        self._port = 0

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._port}/"

    async def start(self) -> "EnterpriseSite":
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        self._port = int(self._server.sockets[0].getsockname()[1])
        return self

    async def close(self) -> None:
        if self._server is not None:
            self._server.close()
            try:
                await self._server.wait_closed()
            except Exception:
                pass
            self._server = None

    async def _handle(self, reader, writer) -> None:
        try:
            await reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            writer.close()
            return
        head = (
            b"HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\n"
            b"Content-Length: " + str(len(self._body)).encode() + b"\r\nConnection: close\r\n\r\n"
        )
        writer.write(head + self._body)
        await writer.drain()
        writer.close()
