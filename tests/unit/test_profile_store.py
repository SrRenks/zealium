"""Profiles: identity persistence, private files, exclusive locks."""

from __future__ import annotations

import socket
from pathlib import Path

import pytest

from zealium.browser.profile_store import ProfileLock, ProfileStore
from zealium.errors import ProfileError, ProfileLocked
from zealium.types import Identity, ProxySpec


def test_create_writes_identity_and_reloads_it(tmp_path: Path) -> None:
    store = ProfileStore(tmp_path)
    identity = Identity(locale="pt-BR", timezone="America/Sao_Paulo", languages=("pt-BR", "pt"))
    profile = store.create("acct", identity=identity)
    assert profile.identity_path.is_file()
    assert profile.user_data_dir.is_dir()
    loaded = store.get("acct")
    assert loaded.identity.locale == "pt-BR"
    assert loaded.identity.languages == ("pt-BR", "pt")


def test_proxy_password_is_not_persisted(tmp_path: Path) -> None:
    store = ProfileStore(tmp_path)
    identity = Identity(proxy=ProxySpec(url="socks5://proxy.test:1080", username="u", password="secret"))
    profile = store.create("proxy", identity=identity)
    stored = profile.identity_path.read_text(encoding="utf-8")
    assert "secret" not in stored
    loaded = store.get("proxy")
    assert loaded.identity.proxy is not None
    assert loaded.identity.proxy.username == "u"
    assert loaded.identity.proxy.password is None


def test_invalid_profile_name_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ProfileError):
        ProfileStore(tmp_path).get("../escape")


def test_lock_is_exclusive_and_releasable(tmp_path: Path) -> None:
    profile = ProfileStore(tmp_path).create("locked")
    first = ProfileLock(profile)
    first.acquire()
    second = ProfileLock(profile)
    with pytest.raises(ProfileLocked):
        second.acquire()
    first.release()
    second.acquire()
    second.release()


def test_stale_lock_from_dead_pid_is_reclaimed(tmp_path: Path) -> None:
    profile = ProfileStore(tmp_path).create("stale")
    profile.lock_path.write_text(f"4194305 {socket.gethostname()}\n", encoding="utf-8")
    lock = ProfileLock(profile)
    lock.acquire()
    lock.release()
    assert not profile.lock_path.exists()


def test_identity_schema_is_versioned(tmp_path: Path) -> None:
    store = ProfileStore(tmp_path)
    profile = store.create("schema")
    loaded = store.get("schema")
    assert loaded.identity.schema == 1
    assert profile.identity.schema == 1


def test_pid_alive_accepts_the_current_process() -> None:
    import os

    from zealium.browser.profile_store import _pid_alive

    assert _pid_alive(os.getpid()) is True


def test_pid_alive_rejects_an_absent_pid() -> None:
    from zealium.browser.profile_store import _pid_alive

    assert _pid_alive(4194305) is False
