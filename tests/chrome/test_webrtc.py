"""WebRTC candidates are suppressed by the launch policy."""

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

_GATHER = r"""
(async () => {
  const pc = new RTCPeerConnection({iceServers: []});
  pc.createDataChannel('x');
  const offer = await pc.createOffer();
  await pc.setLocalDescription(offer);
  await new Promise((resolve) => setTimeout(resolve, 1500));
  const sdp = pc.localDescription ? pc.localDescription.sdp : '';
  pc.close();
  return sdp.split('\n').filter((line) => line.startsWith('a=candidate'));
})()
"""


def test_no_ice_candidates_are_exposed(tmp_path) -> None:
    async def scenario() -> None:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            browser = await engine.open(engine.profile("webrtc"), headless=True)
            try:
                page = await browser.new_page()
                await page.goto("about:blank")
                assert await page.evaluate("typeof RTCPeerConnection") == "function"
                candidates = await page.evaluate(_GATHER)
                assert candidates == []
            finally:
                await browser.close()

    asyncio.run(scenario())
