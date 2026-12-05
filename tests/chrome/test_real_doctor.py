"""Real-browser doctor evidence."""

from __future__ import annotations

import asyncio
import os

import pytest

from zealium import Zealium
from zealium.diagnostics import run_doctor

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]


def test_headless_doctor_scores_full_marks(tmp_path) -> None:
    async def scenario() -> None:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            browser = await engine.open(engine.profile("doctor"), headless=True)
            try:
                report = await run_doctor(browser)
            finally:
                await browser.close()
        assert report.headless is True
        assert report.score == 100.0, report.to_dict()
        names = {check.name for check in report.checks}
        assert "webgl" not in names
        assert "focus" not in names

    asyncio.run(scenario())
