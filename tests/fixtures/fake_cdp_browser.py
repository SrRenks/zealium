"""A fake CDP browser for tests.

It speaks the real wire format on file descriptors 3 and 4, so the pipe
transport, connection, sessions and API can be exercised without Chrome.
"""

from __future__ import annotations

import json
import os

READ_FD = 3
WRITE_FD = 4


class FakeBrowser:
    """Answers the small CDP subset the engine uses at startup."""

    def __init__(self) -> None:
        self.url = "about:blank"
        self.targets = 0
        self.sessions = 0

    def run(self) -> None:
        buffer = b""
        while True:
            chunk = os.read(READ_FD, 65536)
            if not chunk:
                return
            buffer += chunk
            while b"\x00" in buffer:
                raw, buffer = buffer.split(b"\x00", 1)
                if raw:
                    self.handle(json.loads(raw))

    def handle(self, request: dict) -> None:
        method = request.get("method", "")
        params = request.get("params") or {}
        if method == "Browser.getVersion":
            self.reply(request, {"product": "FakeChrome/999.0.0.0", "protocolVersion": "1.3"})
        elif method == "Target.createTarget":
            self.targets += 1
            self.reply(request, {"targetId": f"T{self.targets}"})
        elif method == "Target.attachToTarget":
            self.sessions += 1
            self.reply(request, {"sessionId": f"S{self.sessions}"})
        elif method == "Target.closeTarget":
            self.reply(request, {"success": True})
        elif method == "Target.setAutoAttach":
            self.reply(request, {})
        elif method == "Page.enable":
            self.reply(request, {})
        elif method == "Page.addScriptToEvaluateOnNewDocument":
            self.reply(request, {"identifier": "1"})
        elif method == "Page.createIsolatedWorld":
            self.reply(request, {"executionContextId": 1})
        elif method == "Page.getFrameTree":
            self.reply(request, {"frameTree": {"frame": {"id": "F1", "url": self.url}}})
        elif method == "Page.navigate":
            self.url = str(params.get("url", self.url))
            self.reply(request, {"frameId": "F1"})
            self.event(request, "Page.loadEventFired", {"timestamp": 0})
            self.event(request, "Page.domContentEventFired", {"timestamp": 0})
        elif method == "Runtime.evaluate":
            expression = str(params.get("expression", ""))
            if "webgl_vendor" in expression:
                self.reply(request, {"result": {"type": "object", "value": self.probe()}})
            else:
                self.reply(request, {"result": {"type": "string", "value": self.value(params)}})
        elif method in ("Emulation.setTimezoneOverride", "Emulation.setLocaleOverride"):
            self.reply(request, {})
        else:
            self.reply(request, error={"code": -32601, "message": f"unknown method {method}"})

    def probe(self) -> dict:
        return {
            "user_agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/999.0.0.0 Safari/537.36"
            ),
            "chrome_major": 999,
            "platform": "Linux x86_64",
            "language": "en-US",
            "languages": ["en-US", "en"],
            "timezone": "UTC",
            "webgl_vendor": "Google Inc.",
            "webgl_renderer": "ANGLE (Fake)",
            "headless_hint": False,
        }

    def value(self, params: dict) -> str:
        expression = params.get("expression", "")
        if expression == "document.title":
            return "Fake Title"
        if expression == "document.location.href":
            return self.url
        if expression == "document.documentElement.outerHTML":
            return "<html><body>fake</body></html>"
        if expression == "document.readyState":
            return "complete"
        return "ok"

    def reply(self, request: dict, result: dict | None = None, error: dict | None = None) -> None:
        message: dict = {"id": request.get("id")}
        if request.get("sessionId"):
            message["sessionId"] = request["sessionId"]
        if error is not None:
            message["error"] = error
        else:
            message["result"] = result or {}
        self.write(message)

    def event(self, request: dict, method: str, params: dict) -> None:
        message: dict = {"method": method, "params": params}
        if request.get("sessionId"):
            message["sessionId"] = request["sessionId"]
        self.write(message)

    def write(self, message: dict) -> None:
        payload = json.dumps(message, separators=(",", ":")).encode() + b"\x00"
        view = memoryview(payload)
        while view:
            written = os.write(WRITE_FD, view)
            view = view[written:]


if __name__ == "__main__":
    FakeBrowser().run()
