"""X11 mapping and capability reporting."""

from __future__ import annotations

import os

import pytest

from zealium.errors import Unsupported
from zealium.human.x11 import keysym_name, x11_available


def test_mapping_for_letters_digits_and_shifted_characters() -> None:
    assert keysym_name("a") == ("a", False)
    assert keysym_name("A") == ("a", True)
    assert keysym_name("1") == ("1", False)
    assert keysym_name("!") == ("1", True)
    assert keysym_name(":") == (";", True)
    assert keysym_name(" ") == ("space", False)
    assert keysym_name(".") == ("period", False)


def test_unsupported_character_is_refused() -> None:
    with pytest.raises(ValueError):
        keysym_name("é")


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="no X display")
def test_display_capability_is_reported() -> None:
    assert x11_available() is True


@pytest.mark.skipif(bool(os.environ.get("DISPLAY")), reason="a display is present")
def test_missing_display_is_reported() -> None:
    assert x11_available() is False
