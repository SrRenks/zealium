"""The deprecated 0.1 facade still drives a real browser."""

from __future__ import annotations

import os

import pytest

from zealium import legacy

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]


def test_legacy_launch_and_call_method(tmp_path) -> None:
    shim = legacy.Zealium(profiles_dir=str(tmp_path), chrome_path=EXECUTABLE)
    try:
        shim.launch()
        result = shim.tab.call_method(
            "Runtime.evaluate",
            expression="1+1",
            returnByValue=True,
        )
        assert result["result"]["value"] == 2
    finally:
        shim.close()
