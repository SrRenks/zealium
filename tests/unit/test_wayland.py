"""Wayland capability reporting and refusal."""

from __future__ import annotations

import pytest

from zealium.errors import Unsupported
from zealium.human import wayland


def test_requires_wayland_display_and_ydotool(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    assert wayland.ydotool_available() is False
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setattr(wayland.shutil, "which", lambda name: None)
    assert wayland.ydotool_available() is False
    monkeypatch.setattr(wayland.shutil, "which", lambda name: "/usr/bin/ydotool")
    assert wayland.ydotool_available() is True


def test_input_refuses_without_a_wayland_session(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    with pytest.raises(Unsupported):
        wayland.WaylandInput(object())
