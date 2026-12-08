"""Frame uploads, navigation and nested OOPIF graph."""

from __future__ import annotations

import asyncio
import os

import pytest

from zealium import Zealium

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]

_INNER = b"""<!doctype html><html><body>
<input type="file" id="f"><p id="inside">oopif</p>
</body></html>"""
_NEXT = b"""<!doctype html><html><body><p id="inside">next</p></body></html>"""
_OUTER = b"""<!doctype html><html><body>
<iframe name="inner" src="http://localhost:__PORT__/inner"></iframe>
</body></html>"""
_MIDDLE = b"""<!doctype html><html><body>
<iframe name="deep" src="http://127.0.0.1:__PORT__/nested"></iframe>
</body></html>"""
_NESTED = b"""<!doctype html><html><body><p id="nested">nested</p></body></html>"""


async def _serve(routes: dict[str, bytes], host: str) -> tuple[asyncio.AbstractServer, int]:
    async def handler(reader, writer):
        try:
            request = await reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            writer.close()
            return
        path = request.split(b" ")[1].decode("latin-1")
        body = routes.get(path, routes.get("/", _NEXT))
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: "
            + str(len(body)).encode()
            + b"\r\nConnection: close\r\n\r\n"
            + body
        )
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handler, host, 0)
    return server, int(server.sockets[0].getsockname()[1])


def test_frame_upload_and_navigation(tmp_path) -> None:
    async def scenario() -> None:
        inner_server, inner_port = await _serve(
            {"/inner": _INNER, "/next": _NEXT}, "localhost"
        )
        outer_body = _OUTER.replace(b"__PORT__", str(inner_port).encode())
        outer_server, outer_port = await _serve({"/": outer_body}, "127.0.0.1")
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                browser = await engine.open(engine.profile("ops"), headless=True)
                try:
                    page = await browser.new_page()
                    await page.goto(f"http://127.0.0.1:{outer_port}/")
                    await asyncio.sleep(0.5)
                    frames = await page.frames()
                    inner = [frame for frame in frames if frame.name == "inner"]
                    assert inner and inner[0].session is not None
                    file = tmp_path / "upload.txt"
                    file.write_text("payload", encoding="utf-8")
                    await inner[0].set_input_files("#f", [str(file)])
                    name = await inner[0].evaluate_isolated(
                        "document.querySelector('#f').files[0].name"
                    )
                    assert name == "upload.txt"
                    await inner[0].goto(f"http://localhost:{inner_port}/next")
                    await asyncio.sleep(0.3)
                    assert await inner[0].evaluate_isolated(
                        "document.querySelector('#inside').textContent"
                    ) == "next"
                finally:
                    await browser.close()
        finally:
            inner_server.close()
            outer_server.close()

    asyncio.run(scenario())


def test_nested_oopif_is_listed(tmp_path) -> None:
    async def scenario() -> None:
        nested_server, nested_port = await _serve({"/nested": _NESTED}, "127.0.0.1")
        middle = _MIDDLE.replace(b"__PORT__", str(nested_port).encode())
        middle_server, middle_port = await _serve({"/nested": middle}, "localhost")
        outer = b"""<!doctype html><html><body>
<iframe name="mid" src="http://localhost:__PORT__/nested"></iframe>
</body></html>""".replace(b"__PORT__", str(middle_port).encode())
        outer_server, outer_port = await _serve({"/": outer}, "127.0.0.1")
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                browser = await engine.open(engine.profile("nested"), headless=True)
                try:
                    page = await browser.new_page()
                    await page.goto(f"http://127.0.0.1:{outer_port}/")
                    await asyncio.sleep(1.0)
                    frames = await page.frames()
                    deep = [frame for frame in frames if frame.name == "deep"]
                    assert deep, [(frame.name, frame.url) for frame in frames]
                    assert await deep[0].evaluate_isolated(
                        "document.querySelector('#nested').textContent"
                    ) == "nested"
                finally:
                    await browser.close()
        finally:
            nested_server.close()
            middle_server.close()
            outer_server.close()

    asyncio.run(scenario())


def test_detached_frame_is_removed(tmp_path) -> None:
    async def scenario() -> None:
        nested_server, nested_port = await _serve({"/nested": _NESTED}, "127.0.0.1")
        middle = _MIDDLE.replace(b"__PORT__", str(nested_port).encode())
        middle_server, middle_port = await _serve({"/nested": middle}, "localhost")
        outer = b"""<!doctype html><html><body>
<iframe id="mid" name="mid" src="http://localhost:__PORT__/nested"></iframe>
</body></html>""".replace(b"__PORT__", str(middle_port).encode())
        outer_server, outer_port = await _serve({"/": outer}, "127.0.0.1")
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                browser = await engine.open(engine.profile("detach"), headless=True)
                try:
                    page = await browser.new_page()
                    await page.goto(f"http://127.0.0.1:{outer_port}/")
                    await asyncio.sleep(0.8)
                    assert any(frame.name == "deep" for frame in await page.frames())
                    await page.evaluate("document.querySelector('#mid').remove()")
                    for _ in range(20):
                        await asyncio.sleep(0.1)
                        if not any(frame.name == "deep" for frame in await page.frames()):
                            break
                    assert not any(frame.name == "deep" for frame in await page.frames())
                finally:
                    await browser.close()
        finally:
            nested_server.close()
            middle_server.close()
            outer_server.close()

    asyncio.run(scenario())
