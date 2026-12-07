"""Profile health reads metadata and the cookie store without editing either."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone

from zealium.browser.profile_store import ProfileStore
from zealium.diagnostics.profile import profile_health


def _write_cookies(profile, hosts: int = 2) -> None:
    directory = profile.user_data_dir / "Default"
    directory.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(directory / "Cookies")
    try:
        connection.execute(
            "CREATE TABLE cookies (host_key TEXT, is_persistent INTEGER, "
            "expires_utc INTEGER, creation_utc INTEGER)"
        )
        for index in range(hosts):
            connection.execute(
                "INSERT INTO cookies VALUES (?, 1, 0, 0)",
                (f"host{index}.test",),
            )
        connection.commit()
    finally:
        connection.close()


def _write_meta(profile, close: str = "graceful", days: int = 2) -> None:
    created = datetime.now(timezone.utc) - timedelta(days=days)
    profile.meta_path.write_text(
        json.dumps({"created_at": created.isoformat(), "last_close": close}),
        encoding="utf-8",
    )


def test_empty_profile_is_reported_young_or_stale(tmp_path) -> None:
    profile = ProfileStore(tmp_path).create("empty")
    report = profile_health(profile)
    assert report["verdict"] in ("young", "stale")
    assert "no_history" in report["codes"]
    assert report["cookies"]["total"] == 0


def test_healthy_cookie_store_is_counted(tmp_path) -> None:
    profile = ProfileStore(tmp_path).create("healthy")
    _write_cookies(profile)
    _write_meta(profile)
    report = profile_health(profile)
    assert report["cookies"]["total"] == 2
    assert report["cookies"]["domains"] == 2
    assert "db_corrupt" not in report["codes"]
    assert report["verdict"] in ("ok", "young")


def test_forced_close_is_flagged(tmp_path) -> None:
    profile = ProfileStore(tmp_path).create("forced")
    _write_cookies(profile)
    _write_meta(profile, close="forced")
    report = profile_health(profile)
    assert "close_unflushed" in report["codes"]
    assert report["verdict"] == "stale"


def test_corrupt_cookie_database_is_reported(tmp_path) -> None:
    profile = ProfileStore(tmp_path).create("corrupt")
    directory = profile.user_data_dir / "Default"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "Cookies").write_bytes(b"not a sqlite database")
    report = profile_health(profile)
    assert "db_corrupt" in report["codes"]
    assert report["verdict"] == "corrupt"
