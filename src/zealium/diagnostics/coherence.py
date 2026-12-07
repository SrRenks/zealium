"""Fingerprint coherence checks on a loopback page.

The corpus records canvas, WebGL, fonts, text metrics, audio, codecs, media,
screen and identity signals, then cross-checks them. It never injects values;
a contradiction is reported, not patched.
"""

from __future__ import annotations

import asyncio

COHERENCE_SCRIPT = r"""
(async () => {
  const hash = (text) => {
    let value = 2166136261;
    for (let index = 0; index < text.length; index += 1) {
      value ^= text.charCodeAt(index);
      value = Math.imul(value, 16777619);
    }
    return (value >>> 0).toString(16);
  };
  const paint = () => {
    const canvas = document.createElement('canvas');
    canvas.width = 240; canvas.height = 60;
    const context = canvas.getContext('2d');
    context.textBaseline = 'top';
    context.font = '16px Arial';
    context.fillStyle = '#123456';
    context.fillText('coherence \u2705', 4, 8);
    context.fillStyle = '#abcdef';
    context.fillRect(150, 10, 60, 30);
    return hash(canvas.toDataURL());
  };
  const drawOne = paint();
  const drawTwo = paint();

  const glCanvas = document.createElement('canvas');
  const gl = glCanvas.getContext('webgl');
  let vendor = null;
  let renderer = null;
  let extensions = 0;
  let maxTexture = null;
  if (gl) {
    const info = gl.getExtension('WEBGL_debug_renderer_info');
    vendor = info ? gl.getParameter(info.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR);
    renderer = info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
    extensions = (gl.getSupportedExtensions() || []).length;
    maxTexture = gl.getParameter(gl.MAX_TEXTURE_SIZE);
  }

  const measure = (font) => {
    const canvas = document.createElement('canvas');
    const context = canvas.getContext('2d');
    context.font = '72px ' + font;
    return Math.round(context.measureText('mmmmmmmmmmlli').width * 1000) / 1000;
  };
  const families = ['Arial', 'DejaVu Sans', 'Liberation Sans', 'Noto Sans', 'Ubuntu', 'monospace', 'serif'];
  const metrics = {};
  const present = [];
  for (const family of families) {
    metrics[family] = measure(family);
    if (family !== 'monospace' && family !== 'serif' && metrics[family] !== measure('serif')) {
      present.push(family);
    }
  }

  let audio = null;
  try {
    const context = new OfflineAudioContext(1, 44100, 44100);
    const oscillator = context.createOscillator();
    const gain = context.createGain();
    oscillator.frequency.value = 440;
    gain.gain.value = 0.2;
    oscillator.connect(gain);
    gain.connect(context.destination);
    oscillator.start(0);
    const rendered = await context.startRendering();
    const data = rendered.getChannelData(0);
    audio = {
      hash: hash(Array.from(data.slice(0, 2000)).map((value) => value.toFixed(4)).join(',')),
      sampleRate: context.sampleRate,
      channels: context.destination.channelCount,
    };
  } catch (error) {
    audio = null;
  }

  const video = document.createElement('video');
  const codecs = {
    h264: video.canPlayType('video/mp4; codecs="avc1.42E01E"'),
    vp9: video.canPlayType('video/webm; codecs="vp9"'),
    av1: video.canPlayType('video/mp4; codecs="av01.0.05M.08"'),
    opus: video.canPlayType('audio/webm; codecs="opus"'),
  };

  const resolved = Intl.DateTimeFormat().resolvedOptions();
  return {
    userAgent: navigator.userAgent,
    webdriver: navigator.webdriver === true,
    renderer: renderer,
    marker: typeof window.__zealiumTamper === 'undefined' ? null : window.__zealiumTamper,
    canvas: { first: drawOne, second: drawTwo },
    webgl: { vendor: vendor, renderer: renderer, extensions: extensions, maxTexture: maxTexture },
    fonts: { metrics: metrics, present: present },
    audio: audio,
    codecs: codecs,
    screen: [screen.width, screen.height],
    avail: [screen.availWidth, screen.availHeight],
    window: [innerWidth, innerHeight],
    dpr: devicePixelRatio,
    languages: Array.from(navigator.languages || []),
    language: navigator.language,
    timezone: resolved.timeZone,
    locale: resolved.locale,
    hardwareConcurrency: navigator.hardwareConcurrency,
    pdfViewer: navigator.pdfViewerEnabled,
  };
})()
"""

MAIN_WORLD_SCRIPT = r"""
(() => {
  const canvas = document.createElement('canvas');
  const gl = canvas.getContext('webgl');
  let renderer = null;
  if (gl) {
    const info = gl.getExtension('WEBGL_debug_renderer_info');
    renderer = info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
  }
  const resolved = Intl.DateTimeFormat().resolvedOptions();
  return {
    userAgent: navigator.userAgent,
    webdriver: navigator.webdriver === true,
    renderer: renderer,
    marker: window.__zealiumTamper ?? null,
    timezone: resolved.timeZone,
    dpr: devicePixelRatio,
    screen: [screen.width, screen.height],
    hardwareConcurrency: navigator.hardwareConcurrency,
  };
})()
"""


def evaluate_coherence(data: dict) -> dict:
    """Cross-check a raw signal payload and return pass/fail checks."""

    checks: list[dict] = []

    def add(name: str, ok: bool, detail: object) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    canvas = data.get("canvas") or {}
    add(
        "canvas_stable",
        bool(canvas.get("first")) and canvas.get("first") == canvas.get("second"),
        canvas,
    )
    webgl = data.get("webgl") or {}
    renderer = str(webgl.get("renderer") or "")
    add(
        "webgl_hardware",
        bool(renderer) and "swiftshader" not in renderer.lower(),
        renderer,
    )
    fonts = data.get("fonts") or {}
    present = list(fonts.get("present") or [])
    add("fonts_present", len(present) >= 3, present)
    metrics = fonts.get("metrics") or {}
    add("text_metrics", len(set(metrics.values())) >= 2, metrics)
    add("fonts_distinct", len(set(metrics.values())) >= 2, sorted(set(metrics.values())))
    audio = data.get("audio")
    add("audio_present", bool(audio), audio)
    add(
        "audio_config",
        isinstance(audio, dict) and int(audio.get("sampleRate") or 0) > 0
        and int(audio.get("channels") or 0) > 0,
        audio if isinstance(audio, dict) else None,
    )
    main_world = data.get("main_world") or {}
    add("world_consistency", _world_matches(data, main_world), main_world)
    codecs = data.get("codecs") or {}
    add("codec_support", any(bool(value) for value in codecs.values()), codecs)
    screen = data.get("screen") or [0, 0]
    avail = data.get("avail") or screen
    add("taskbar", int(avail[1]) < int(screen[1]), {"screen": screen, "avail": avail})
    languages = data.get("languages") or []
    add(
        "language_consistency",
        bool(languages) and data.get("language") in languages,
        {"language": data.get("language"), "languages": languages},
    )
    add("timezone", bool(data.get("timezone")), data.get("timezone"))
    add("locale", bool(data.get("locale")), data.get("locale"))
    add(
        "dpr",
        float(data.get("dpr") or 0) > 0,
        data.get("dpr"),
    )
    add(
        "hardware_concurrency",
        int(data.get("hardwareConcurrency") or 0) > 0,
        data.get("hardwareConcurrency"),
    )
    passed = sum(1 for check in checks if check["ok"])
    return {
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "score": round(passed / len(checks), 3),
    }


async def run_coherence(page) -> dict:
    """Run the corpus in both worlds and return the verdict."""

    data = await page.evaluate_isolated(COHERENCE_SCRIPT)
    if not isinstance(data, dict):
        raise ValueError("coherence script returned no payload")
    main_world = await page.evaluate(MAIN_WORLD_SCRIPT)
    if isinstance(main_world, dict):
        data["main_world"] = main_world
    return evaluate_coherence(data)


class CoherenceSite:
    """A loopback page for the coherence corpus."""

    def __init__(self, body: bytes | None = None) -> None:
        self._body = body or b"<!doctype html><html><body><h1>coherence</h1></body></html>"
        self._server: asyncio.AbstractServer | None = None
        self._port = 0

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._port}/"

    async def start(self) -> "CoherenceSite":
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

def _world_matches(isolated: dict, main: dict) -> bool:
    if not main:
        return False
    for key in (
        "userAgent",
        "webdriver",
        "renderer",
        "marker",
        "timezone",
        "dpr",
        "hardwareConcurrency",
    ):
        if isolated.get(key) != main.get(key):
            return False
    return isolated.get("screen") == main.get("screen")

