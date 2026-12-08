"""The exact command inventory and session rules."""

from __future__ import annotations

import pytest

from zealium.cdp.methods import ALLOWED, check, is_allowed
from zealium.errors import ForbiddenCommand

EXPECTED = {
    "Browser.close",
    "Browser.getVersion",
    "Browser.setDownloadBehavior",
    "Accessibility.getFullAXTree",
    "DOM.getBoxModel",
    "DOM.getFrameOwner",
    "DOM.setFileInputFiles",
    "Emulation.setLocaleOverride",
    "Emulation.setTimezoneOverride",
    "Emulation.setUserAgentOverride",
    "Input.dispatchKeyEvent",
    "Input.dispatchMouseEvent",
    "Input.insertText",
    "Network.enable",
    "Network.disable",
    "Network.getCookies",
    "Network.setCookies",
    "Page.addScriptToEvaluateOnNewDocument",
    "Page.captureScreenshot",
    "Page.createIsolatedWorld",
    "Page.enable",
    "Page.getFrameTree",
    "Page.handleJavaScriptDialog",
    "Page.navigate",
    "Runtime.evaluate",
    "Runtime.runIfWaitingForDebugger",
    "Target.attachToTarget",
    "Target.closeTarget",
    "Target.createTarget",
    "Target.setAutoAttach",
}


def test_allowlist_is_exactly_the_golden_set() -> None:
    assert set(ALLOWED) == EXPECTED


def test_unlisted_page_method_is_refused() -> None:
    assert is_allowed("Page.printToPDF") is False


def test_browser_method_rejects_a_session() -> None:
    with pytest.raises(ForbiddenCommand):
        check("Browser.close", "S1")


def test_child_method_requires_a_session() -> None:
    with pytest.raises(ForbiddenCommand):
        check("Page.enable")
    check("Page.enable", "S1")


def test_target_methods_allow_both_scopes() -> None:
    check("Target.setAutoAttach")
    check("Target.setAutoAttach", "S1")
