"""Profile storage: directories, identity files and locks.

A profile is the unit of identity, storage and concurrency. The lock is advisory
and local: it stops two engine processes from sharing one user-data directory,
and stale locks from a dead PID are reclaimed.
"""

from __future__ import annotations

import json
import os
import re
import socket
import tempfile
from dataclasses import asdict, fields
from pathlib import Path
from typing import Any

from ..errors import ProfileError, ProfileLocked
from ..types import Identity, Profile, ProxySpec

_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class ProfileStore:
    """Creates, loads and locks profiles under one root directory."""

    def __init__(self, root: str | os.PathLike[str]) -> None:
        self.root = Path(root).expanduser()

    def get(self, name: str, *, identity: Identity | None = None) -> Profile:
        """Return a profile handle, loading its identity when one is stored."""

        _validate_name(name)
        profile = Profile(name=name, root=self.root, identity=identity or Identity())
        if identity is None and profile.identity_path.is_file():
            return Profile(
                name=name,
                root=self.root,
                identity=self.load_identity(profile),
            )
        return profile

    def create(self, name: str, *, identity: Identity | None = None) -> Profile:
        """Create the profile directories and identity file if missing."""

        profile = self.get(name, identity=identity)
        _ensure_private_dir(profile.path)
        _ensure_private_dir(profile.user_data_dir)
        if not profile.identity_path.exists():
            self.save_identity(profile)
        return profile

    def load_identity(self, profile: Profile) -> Identity:
        try:
            data = json.loads(profile.identity_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ProfileError(
                f"profile {profile.name!r} has an unreadable identity file",
                context={"path": str(profile.identity_path)},
            ) from exc
        if not isinstance(data, dict):
            raise ProfileError(f"profile {profile.name!r} identity is not an object")
        return _identity_from_dict(data)

    def save_identity(self, profile: Profile) -> None:
        _ensure_private_dir(profile.path)
        payload = json.dumps(_identity_to_dict(profile.identity), indent=2, sort_keys=True)
        _atomic_write(profile.identity_path, payload + "\n")


class ProfileLock:
    """Exclusive, advisory lock for one profile directory."""

    def __init__(self, profile: Profile) -> None:
        self._profile = profile
        self._held = False

    def acquire(self) -> None:
        if self._held:
            return
        _ensure_private_dir(self._profile.path)
        for _ in range(2):
            try:
                descriptor = os.open(
                    self._profile.lock_path,
                    os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                    0o600,
                )
            except FileExistsError:
                if self._reclaim_stale():
                    continue
                raise ProfileLocked(
                    f"profile {self._profile.name!r} is locked by another process",
                    context={"path": str(self._profile.lock_path)},
                ) from None
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(f"{os.getpid()} {socket.gethostname()}\n")
            self._held = True
            return
        raise ProfileLocked(f"profile {self._profile.name!r} could not be locked")

    def release(self) -> None:
        if not self._held:
            return
        self._held = False
        try:
            self._profile.lock_path.unlink()
        except FileNotFoundError:
            return

    def _reclaim_stale(self) -> bool:
        try:
            content = self._profile.lock_path.read_text(encoding="utf-8").split()
            pid = int(content[0])
            host = content[1] if len(content) > 1 else ""
        except (OSError, ValueError):
            return False
        if host and host != socket.gethostname():
            return False
        if _pid_alive(pid):
            return False
        try:
            self._profile.lock_path.unlink()
            return True
        except FileNotFoundError:
            return True


def _identity_to_dict(identity: Identity) -> dict[str, Any]:
    data = asdict(identity)
    proxy = identity.proxy
    if isinstance(proxy, ProxySpec):
        data["proxy"] = proxy.to_dict()
    return data


def _identity_from_dict(data: dict[str, Any]) -> Identity:
    payload = dict(data)
    proxy = payload.get("proxy")
    if isinstance(proxy, dict):
        payload["proxy"] = ProxySpec(
            url=str(proxy.get("url", "")),
            username=proxy.get("username"),
            password=proxy.get("password"),
        )
    languages = payload.get("languages")
    if isinstance(languages, list):
        payload["languages"] = tuple(str(item) for item in languages)
    allowed = {field.name for field in fields(Identity)}
    return Identity(**{key: value for key, value in payload.items() if key in allowed})


def _validate_name(name: str) -> None:
    if not _NAME.match(name):
        raise ProfileError(
            "profile name must match [A-Za-z0-9][A-Za-z0-9._-]{0,63}",
            context={"name": name},
        )


def _ensure_private_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        path.chmod(0o700)


def _atomic_write(path: Path, content: str) -> None:
    descriptor, temporary = tempfile.mkstemp(dir=str(path.parent), prefix=".identity-")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.replace(temporary, path)
        if os.name != "nt":
            path.chmod(0o600)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        return _pid_alive_windows(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return True
    return True


def _pid_alive_windows(pid: int) -> bool:
    """Probe a Windows process without os.kill, which would terminate it."""

    import ctypes

    still_active = 259
    access = 0x1000 | 0x00100000  # PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(access, False, pid)
    if not handle:
        return False
    try:
        exit_code = ctypes.c_ulong()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
            return True
        return exit_code.value == still_active
    finally:
        kernel32.CloseHandle(handle)
