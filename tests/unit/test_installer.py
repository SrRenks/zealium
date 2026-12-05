"""Installer: checksum, safe extraction and binary discovery."""

from __future__ import annotations

import os
import zipfile

import pytest

from zealium.errors import InstallError
from zealium.installer import install_archive, sha256_file


def _archive(path, entries):
    with zipfile.ZipFile(path, "w") as bundle:
        for name, content in entries.items():
            bundle.writestr(name, content)
    return path


def test_install_archive_records_digest_and_finds_binary(tmp_path) -> None:
    archive = _archive(tmp_path / "chrome.zip", {"chrome-linux64/chrome": "#!/bin/sh\n"})
    destination = tmp_path / "browsers"
    binary = install_archive(archive, destination, expected_sha256=sha256_file(archive))
    assert binary == destination / "chrome-linux64" / "chrome"
    assert (destination / "manifest.json").is_file()
    if os.name != "nt":
        assert binary.stat().st_mode & 0o111


def test_checksum_mismatch_is_refused(tmp_path) -> None:
    archive = _archive(tmp_path / "chrome.zip", {"chrome-linux64/chrome": "x"})
    with pytest.raises(InstallError):
        install_archive(archive, tmp_path / "out", expected_sha256="0" * 64)


def test_parent_traversal_is_refused(tmp_path) -> None:
    archive = _archive(tmp_path / "evil.zip", {"../evil.txt": "bad"})
    with pytest.raises(InstallError):
        install_archive(archive, tmp_path / "out")
    assert not (tmp_path / "evil.txt").exists()
