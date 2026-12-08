"""The accessibility tree sees a closed shadow DOM control."""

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

_PAGE = "data:text/html,<div id=host></div><script>const r=document.getElementById('host').attachShadow({mode:'closed'});r.innerHTML='<button>Closed Secret</button>';</script>"


def test_closed_shadow_is_in_ax_tree(tmp_path) -> None:
    async def scenario() -> list[dict]:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            browser = await engine.open(engine.profile("ax"), headless=True)
            try:
                page = await browser.new_page()
                await page.goto(_PAGE)
                snapshot = await page.snapshot()
                assert all("Closed Secret" not in (node.name or "") for node in snapshot.nodes)
                return await page.ax_snapshot()
            finally:
                await browser.close()

    nodes = asyncio.run(scenario())
    names = [
        node.get("name", {}).get("value")
        for node in nodes
        if isinstance(node.get("name"), dict)
    ]
    assert "Closed Secret" in names
