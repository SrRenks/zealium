"""Flag policy: stock-like, no automation flags, no surprises."""

from __future__ import annotations

from pathlib import Path

import pytest

from zealium.browser import flags as flags_module
from zealium.browser.flags import LaunchOptions, build_flags, validate
from zealium.errors import ForbiddenFlag


def _options(tmp_path: Path) -> LaunchOptions:
    return LaunchOptions(user_data_dir=tmp_path)


def test_build_has_pipe_profile_and_no_automation_flag(tmp_path: Path) -> None:
    flags = build_flags("/usr/bin/chrome", _options(tmp_path))
    assert flags[0] == "/usr/bin/chrome"
    assert "--remote-debugging-pipe" in flags
    assert f"--user-data-dir={tmp_path}" in flags
    assert "--disable-blink-features=AutomationControlled" in flags
    assert "--webrtc-ip-handling-policy=disable_non_proxied_udp" in flags
    assert not any(flag.startswith("--force-webrtc") for flag in flags)

    with_agent = build_flags(
        "/bin/chrome",
        LaunchOptions(user_data_dir=Path("/tmp/p"), headless=True, user_agent="UA/1"),
    )
    assert "--user-agent=UA/1" in with_agent
    assert "--enable-automation" not in flags
    assert "--disable-extensions" not in flags


def test_headless_is_opt_in(tmp_path: Path) -> None:
    flags = build_flags("chrome", LaunchOptions(user_data_dir=tmp_path, headless=True))
    assert "--headless=new" in flags


def test_proxy_language_and_custom_window(tmp_path: Path) -> None:
    options = LaunchOptions(
        user_data_dir=tmp_path,
        proxy="socks5://127.0.0.1:1080",
        lang="pt-BR",
        accept_lang="pt-BR,pt",
        window_size="1366,768",
    )
    flags = build_flags("chrome", options)
    assert "--proxy-server=socks5://127.0.0.1:1080" in flags
    assert "--lang=pt-BR" in flags
    assert "--accept-lang=pt-BR,pt" in flags
    assert "--window-size=1366,768" in flags


def test_small_shm_adds_the_container_flag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(flags_module, "_shm_is_small", lambda: True)
    built = build_flags("chrome", LaunchOptions(user_data_dir=tmp_path))
    assert "--disable-dev-shm-usage" in built


def test_large_shm_does_not_add_the_container_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(flags_module, "_shm_is_small", lambda: False)
    built = build_flags("chrome", LaunchOptions(user_data_dir=tmp_path))
    assert "--disable-dev-shm-usage" not in built


def test_validate_rejects_automation_flag() -> None:
    with pytest.raises(ForbiddenFlag):
        validate(["chrome", "--enable-automation"])


def test_validate_rejects_unknown_flag() -> None:
    with pytest.raises(ForbiddenFlag):
        validate(["chrome", "--disable-gpu"])


def test_validate_rejects_stray_argument() -> None:
    with pytest.raises(ForbiddenFlag):
        validate(["chrome", "https://example.test"])


def test_debug_port_is_refused(tmp_path) -> None:
    import pytest

    from zealium.browser.flags import LaunchOptions, build_flags
    from zealium.errors import ForbiddenFlag

    with pytest.raises(ForbiddenFlag):
        build_flags(
            "/bin/true",
            LaunchOptions(user_data_dir=tmp_path, debug_port=9222),
        )
