"""Brand classification from the browser version string."""

from __future__ import annotations

from zealium.browser.launcher import _branded_from_version, _user_agent_from_version


def test_chrome_for_testing_is_not_branded() -> None:
    text = "Google Chrome for Testing 158.0.8127.107"
    assert _branded_from_version(text) is False
    assert "Chrome/158.0.8127.107" in (_user_agent_from_version(text) or "")


def test_stable_google_chrome_is_branded() -> None:
    assert _branded_from_version("Google Chrome 158.0.8127.107") is True


def test_chromium_and_missing_output_are_not_branded() -> None:
    assert _branded_from_version("Chromium 158.0.8127.107") is False
    assert _branded_from_version(None) is False
