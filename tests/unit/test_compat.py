"""External browser inspection."""

from __future__ import annotations

import os
import stat
import sys

import pytest

from zealium.browser.compat import verify_executable

posix_only = pytest.mark.skipif(sys.platform == "win32", reason="POSIX shell fixture")


def _script(tmp_path, body: str):
    path = tmp_path / "chrome"
    path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


@posix_only
def test_chrome_like_binary_is_reported(tmp_path) -> None:
    report = verify_executable(_script(tmp_path, 'echo "Google Chrome 158.0.1"'))
    assert report["exists"] is True
    assert report["chrome_like"] is True
    assert report["supported"] is True
    assert report["version"] == "158.0.1"


@posix_only
def test_non_chrome_output_is_rejected(tmp_path) -> None:
    report = verify_executable(_script(tmp_path, 'echo "not a browser"'))
    assert report["chrome_like"] is False
    assert report["supported"] is False


def test_missing_binary_is_reported(tmp_path) -> None:
    report = verify_executable(tmp_path / "missing")
    assert report["exists"] is False
    assert report["supported"] is False


@posix_only
def test_non_executable_file_is_reported(tmp_path) -> None:
    path = tmp_path / "chrome"
    path.write_text("#!/bin/sh\necho 'Google Chrome 1.0'\n", encoding="utf-8")
    path.chmod(0o600)
    report = verify_executable(path)
    assert report["executable"] is False
    assert report["supported"] is False
    assert os.access(path, os.X_OK) is False
