"""Read-only profile health: metadata, cookie store and lock state.

The report never decrypts cookie values and never edits Chrome's database. It
states what the profile can prove about itself and returns codes, not a score.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from ..types import Profile

_WEBKIT_EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)


def profile_health(profile: Profile) -> dict[str, Any]:
    """Return a read-only health report for one profile."""

    meta = _read_meta(profile)
    cookies = _cookie_stats(profile)
    age_days = _age_days(meta.get("created_at"))
    codes = _file_codes(profile)
    codes.extend(_meta_codes(meta, age_days))
    codes.extend(_cookie_codes(cookies))
    return {
        "profile": profile.name,
        "verdict": _verdict(codes),
        "codes": codes,
        "age_days": age_days,
        "identity_ok": profile.identity_path.is_file(),
        "meta": meta,
        "cookies": cookies,
    }


def _read_meta(profile: Profile) -> dict[str, Any]:
    try:
        loaded = json.loads(profile.meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _file_codes(profile: Profile) -> list[str]:
    codes: list[str] = []
    if not profile.identity_path.is_file():
        codes.append("no_identity")
    if profile.lock_path.exists():
        codes.append("locked")
    return codes


def _meta_codes(meta: dict[str, Any], age_days: float | None) -> list[str]:
    codes: list[str] = []
    if not meta:
        codes.append("no_meta")
    if age_days is not None and age_days < 1:
        codes.append("young_profile")
    if meta.get("last_close") != "graceful":
        codes.append("close_unflushed")
    return codes


def _cookie_codes(cookies: dict[str, Any]) -> list[str]:
    codes: list[str] = []
    if cookies["total"] == 0:
        codes.append("no_history")
    if cookies["session"] > 0:
        codes.append("session_cookies")
    if cookies["expired"] > 0:
        codes.append("expired_cookies")
    if cookies["domains_over_limit"] > 0:
        codes.append("domain_limit")
    if cookies["db_corrupt"]:
        codes.append("db_corrupt")
    return codes


def _age_days(created_at: object) -> float | None:
    if not isinstance(created_at, str):
        return None
    try:
        created = datetime.fromisoformat(created_at)
    except ValueError:
        return None
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return round((datetime.now(timezone.utc) - created).total_seconds() / 86400, 2)


def _cookie_stats(profile: Profile) -> dict[str, Any]:
    database = profile.user_data_dir / "Default" / "Cookies"
    stats: dict[str, Any] = {
        "total": 0,
        "domains": 0,
        "session": 0,
        "expired": 0,
        "domains_over_limit": 0,
        "db_corrupt": False,
        "db_present": database.is_file(),
    }
    if not database.is_file():
        return stats
    now = int((datetime.now(timezone.utc) - _WEBKIT_EPOCH).total_seconds() * 1_000_000)
    try:
        connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
        try:
            check = connection.execute("PRAGMA quick_check").fetchone()
            if not check or check[0] != "ok":
                stats["db_corrupt"] = True
                return stats
            row = connection.execute(
                "SELECT COUNT(*), COUNT(DISTINCT host_key), "
                "COALESCE(SUM(is_persistent = 0), 0), "
                "COALESCE(SUM(expires_utc > 0 AND expires_utc < ?), 0) "
                "FROM cookies",
                (now,),
            ).fetchone()
            over = connection.execute(
                "SELECT COALESCE(SUM(count > 180), 0) FROM "
                "(SELECT host_key, COUNT(*) AS count FROM cookies GROUP BY host_key)"
            ).fetchone()
        finally:
            connection.close()
    except sqlite3.Error:
        stats["db_corrupt"] = True
        return stats
    stats.update(
        {
            "total": int(row[0]),
            "domains": int(row[1]),
            "session": int(row[2]),
            "expired": int(row[3]),
            "domains_over_limit": int(over[0]) if over else 0,
        }
    )
    if stats["total"] > 3300:
        stats["total_over_limit"] = True
    return stats


def _verdict(codes: list[str]) -> str:
    for verdict, names in (
        ("corrupt", {"db_corrupt"}),
        ("locked", {"locked"}),
        ("stale", {"close_unflushed", "session_cookies", "expired_cookies"}),
        ("young", {"young_profile", "no_meta", "no_history"}),
    ):
        if names.intersection(codes):
            return verdict
    return "ok"
