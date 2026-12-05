"""Install a browser build from a trusted archive.

Chrome for Testing publishes no checksums, so the archive digest is recorded at
install time and can be compared on later installs. Extraction refuses absolute
paths and parent traversal; the binary is marked executable.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

from .errors import InstallError

_CFT_VERSIONS = "https://googlechromelabs.github.io/chrome-for-testing/last-known-good-versions-with-downloads.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def install_archive(
    archive: Path,
    destination: Path,
    *,
    expected_sha256: str | None = None,
) -> Path:
    """Extract a browser archive and return the binary path."""

    archive = Path(archive)
    if not archive.is_file():
        raise InstallError(f"archive not found: {archive}")
    digest = sha256_file(archive)
    if expected_sha256 and digest.lower() != expected_sha256.lower():
        raise InstallError(
            f"archive checksum mismatch: expected {expected_sha256}, got {digest}",
            context={"expected": expected_sha256, "actual": digest},
        )
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            _check_member(member.filename)
        bundle.extractall(destination)
    binary = _find_binary(destination)
    if binary is None:
        raise InstallError(f"no browser binary inside {archive.name}")
    if os.name != "nt":
        binary.chmod(0o755)
    manifest = {
        "archive": archive.name,
        "sha256": digest,
        "binary": str(binary.relative_to(destination)),
    }
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return binary


def download_chrome_for_testing(
    destination: Path,
    *,
    channel: str = "stable",
) -> Path:
    """Download the current Chrome for Testing build and install it."""

    url = _download_url(channel)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as temporary:
        archive = Path(temporary.name)
    try:
        with urllib.request.urlopen(url, timeout=120) as response, open(archive, "wb") as handle:
            shutil.copyfileobj(response, handle)
        return install_archive(archive, destination)
    finally:
        archive.unlink(missing_ok=True)


def _download_url(channel: str) -> str:
    with urllib.request.urlopen(_CFT_VERSIONS, timeout=60) as response:
        payload = json.load(response)
    channels = payload.get("channels", {})
    name = channel.capitalize()
    if name not in channels:
        raise InstallError(f"unknown Chrome for Testing channel {channel!r}")
    for item in channels[name]["downloads"]["chrome"]:
        if item.get("platform") == "linux64":
            return str(item["url"])
    raise InstallError("Chrome for Testing has no linux64 build for this channel")


def _check_member(name: str) -> None:
    path = Path(name)
    if path.is_absolute() or ".." in path.parts:
        raise InstallError(f"archive contains an unsafe path: {name!r}")


def _find_binary(destination: Path) -> Path | None:
    for candidate in destination.rglob("*"):
        if candidate.is_file() and candidate.name in ("chrome", "chromium", "msedge"):
            return candidate
    return None
