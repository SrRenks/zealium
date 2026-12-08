"""Minimal HAR 1.2 recording from CDP Network events.

The recorder builds entries from request and response events. It records
headers and timings, not bodies, cookies or WebSocket frames.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qsl

from .._version import __version__


class HarRecorder:
    """Collect one page session's requests into a HAR 1.2 log."""

    def __init__(self, connection: Any, session: Any) -> None:
        self._connection = connection
        self._session = session
        self._requests: dict[str, dict[str, Any]] = {}
        self._responses: dict[str, dict[str, Any]] = {}
        self._started = False

    async def start(self) -> None:
        if self._started:
            raise RuntimeError("HAR recorder already started")
        self._connection.add_listener("Network.requestWillBeSent", self._on_request)
        self._connection.add_listener("Network.responseReceived", self._on_response)
        self._started = True
        await self._session.send("Network.enable", {})

    async def stop(self) -> dict[str, Any]:
        if not self._started:
            raise RuntimeError("HAR recorder is not running")
        self._started = False
        self._connection.remove_listener("Network.requestWillBeSent", self._on_request)
        self._connection.remove_listener("Network.responseReceived", self._on_response)
        await self._session.send("Network.disable", {})
        return {
            "log": {
                "version": "1.2",
                "creator": {"name": "zealium", "version": __version__},
                "entries": [
                    self._entry(self._requests[key], self._responses.get(key))
                    for key in sorted(self._requests, key=lambda item: self._requests[item].get("wallTime", 0))
                ],
            }
        }

    def _on_request(self, message: dict[str, Any]) -> None:
        if message.get("sessionId") != self._session.session_id:
            return
        params = message.get("params") or {}
        request_id = str(params.get("requestId") or "")
        if request_id:
            self._requests[request_id] = params

    def _on_response(self, message: dict[str, Any]) -> None:
        if message.get("sessionId") != self._session.session_id:
            return
        params = message.get("params") or {}
        request_id = str(params.get("requestId") or "")
        if request_id:
            self._responses[request_id] = params

    def _entry(self, request_event: dict[str, Any], response_event: dict[str, Any] | None) -> dict[str, Any]:
        request = request_event.get("request") or {}
        response = (response_event or {}).get("response") or {}
        started = float(request_event.get("wallTime") or 0.0)
        request_time = float(request_event.get("timestamp") or 0.0)
        response_time = float((response_event or {}).get("timestamp") or request_time)
        elapsed = max(0.0, (response_time - request_time) * 1000)
        url = str(request.get("url") or "")
        return {
            "startedDateTime": datetime.fromtimestamp(started, timezone.utc).isoformat(),
            "time": round(elapsed, 3),
            "request": {
                "method": str(request.get("method") or "GET"),
                "url": url,
                "httpVersion": str(response.get("protocol") or "").upper(),
                "cookies": [],
                "headers": _header_list(request.get("headers")),
                "queryString": [{"name": key, "value": value} for key, value in parse_qsl(url.split("?", 1)[1] if "?" in url else "")],
                "headersSize": -1,
                "bodySize": -1,
            },
            "response": {
                "status": int(response.get("status") or 0),
                "statusText": str(response.get("statusText") or ""),
                "httpVersion": str(response.get("protocol") or "").upper(),
                "cookies": [],
                "headers": _header_list(response.get("headers")),
                "content": {"size": -1, "mimeType": str(response.get("mimeType") or "")},
                "redirectURL": str(_header_map(response.get("headers")).get("Location") or ""),
                "headersSize": -1,
                "bodySize": -1,
            },
            "cache": {},
            "timings": {
                "blocked": -1,
                "dns": -1,
                "connect": -1,
                "send": 0,
                "wait": round(elapsed, 3),
                "receive": 0,
                "ssl": -1,
            },
        }


def _header_map(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    return {str(key): str(value) for key, value in raw.items()}


def _header_list(raw: Any) -> list[dict[str, str]]:
    return [{"name": key, "value": value} for key, value in _header_map(raw).items()]
