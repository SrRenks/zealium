"""Keystroke model: key, code, text and the delays between them.

Only characters a US layout can type without an input method are modelled here.
Anything else raises, instead of silently producing an event sequence that a
real keyboard would never produce.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from .trajectory import dwell, flight

_LETTERS = {chr(code): (chr(code), f"Key{chr(code).upper()}", code - 32) for code in range(ord("a"), ord("z") + 1)}
_DIGITS = {str(digit): (str(digit), f"Digit{digit}", 48 + digit) for digit in range(10)}
_PUNCTUATION = {
    " ": (" ", "Space", 32),
    ".": (".", "Period", 190),
    ",": (",", "Comma", 188),
    "-": ("-", "Minus", 189),
    "'": ("'", "Quote", 222),
}
_SHIFTED = {
    "_": ("-", "Minus", 189),
    ":": (";", "Semicolon", 186),
    "?": ("/", "Slash", 191),
    "!": ("1", "Digit1", 49),
    "@": ("2", "Digit2", 50),
}


@dataclass(frozen=True, slots=True)
class Keystroke:
    key: str
    code: str
    key_code: int
    text: str
    shift: bool
    hold: float
    pause: float


def strokes_for(text: str, rng: random.Random, speed: float = 1.0) -> list[Keystroke]:
    """Build the keystrokes for a string, in order."""

    strokes: list[Keystroke] = []
    for character in text:
        key, code, key_code, shift = _mapping(character)
        strokes.append(
            Keystroke(
                key=key,
                code=code,
                key_code=key_code,
                text=character,
                shift=shift,
                hold=dwell(rng, speed),
                pause=flight(rng, speed),
            )
        )
    return strokes


def _mapping(character: str) -> tuple[str, str, int, bool]:
    if character in _LETTERS:
        return (*_LETTERS[character], False)
    if character in _DIGITS:
        return (*_DIGITS[character], False)
    if character in _PUNCTUATION:
        return (*_PUNCTUATION[character], False)
    if character in _SHIFTED:
        key, code, key_code = _SHIFTED[character]
        return key, code, key_code, True
    if character.isupper() and character.lower() in _LETTERS:
        key, code, key_code = _LETTERS[character.lower()]
        return character, code, key_code, True
    raise ValueError(
        f"character {character!r} is not supported by the keystroke model; "
        "use insert_text for IME input"
    )
