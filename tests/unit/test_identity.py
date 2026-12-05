"""Identity resolution and the no-lie invariant."""

from __future__ import annotations

import pytest

from zealium.errors import IdentityConflict
from zealium.identity import GeoFacts, HostFacts, resolve, violations
from zealium.types import Identity

HOST = HostFacts(
    os="windows",
    arch="x86_64",
    chrome_major=131,
    timezone="America/Sao_Paulo",
    locale="en-US",
    languages=("en-US", "en"),
)
GEO = GeoFacts(
    country="BR",
    region="SP",
    city="Sao Paulo",
    timezone="America/Sao_Paulo",
    locales=("pt-BR",),
)


def test_unset_fields_come_from_the_host_and_geo() -> None:
    resolved = resolve("acct", Identity(), HOST, GEO)
    assert resolved.os == "windows"
    assert resolved.arch == "x86_64"
    assert resolved.chrome_major == 131
    assert resolved.timezone == "America/Sao_Paulo"
    assert resolved.locale == "pt-BR"
    assert resolved.languages == ("pt-BR", "pt")


def test_explicit_fields_win_over_geo() -> None:
    resolved = resolve("acct", Identity(locale="en-US"), HOST, GEO)
    assert resolved.locale == "en-US"
    assert resolved.languages == ("en-US", "en")


def test_explicit_languages_imply_locale() -> None:
    resolved = resolve("acct", Identity(languages=("pt-BR", "pt")), HOST, GEO)
    assert resolved.locale == "pt-BR"


def test_timezone_contradicting_the_exit_is_refused() -> None:
    with pytest.raises(IdentityConflict) as caught:
        resolve("acct", Identity(timezone="Europe/Lisbon"), HOST, GEO)
    assert "timezone" in str(caught.value)


def test_chrome_major_contradicting_the_binary_is_refused() -> None:
    with pytest.raises(IdentityConflict):
        resolve("acct", Identity(chrome_major=120), HOST, GEO)


def test_unknown_timezone_is_refused() -> None:
    with pytest.raises(IdentityConflict):
        resolve("acct", Identity(timezone="Mars/Olympus"), HOST, GEO)


def test_language_must_agree_with_locale() -> None:
    with pytest.raises(IdentityConflict):
        resolve("acct", Identity(locale="pt-BR", languages=("en-US",)), HOST, GEO)


def test_allow_incoherent_lets_a_contradiction_through() -> None:
    identity = Identity(timezone="Europe/Lisbon", allow_incoherent=True)
    resolved = resolve("acct", identity, HOST, GEO)
    assert resolved.timezone == "Europe/Lisbon"


def test_seed_is_deterministic_and_profile_bound() -> None:
    first = resolve("acct", Identity(), HOST, GEO)
    second = resolve("acct", Identity(), HOST, GEO)
    other = resolve("other", Identity(), HOST, GEO)
    assert first.seed == second.seed
    assert first.seed != other.seed
    assert len(first.seed or "") == 16


def test_explicit_os_is_checked_against_the_host() -> None:
    with pytest.raises(IdentityConflict):
        resolve("acct", Identity(os="linux"), HOST, GEO)


def test_violations_lists_every_problem() -> None:
    identity = Identity(os="linux", chrome_major=120, webrtc="nonsense")
    problems = violations(identity, HOST, GEO)
    assert len(problems) == 3
