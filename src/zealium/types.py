"""Value types shared by the public API and the engine.

Identity is what a profile claims about its environment. It is declared here and
resolved against the host and the exit IP by the identity layer; the engine never
patches a value that contradicts a resolved fact.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class ProxySpec:
    """A proxy endpoint. Credentials stay out of logs and out of argv."""

    url: str
    username: str | None = None
    password: str | None = None

    def masked(self) -> str:
        if not self.username:
            return self.url
        scheme, separator, rest = self.url.partition("://")
        if not separator:
            return self.url
        host = rest.rsplit("@", 1)[-1]
        return f"{scheme}://{self.username}:***@{host}"

    def to_dict(self, *, include_password: bool = False) -> dict[str, Any]:
        return {
            "url": self.url,
            "username": self.username,
            "password": self.password if include_password else None,
        }


@dataclass(frozen=True, slots=True)
class Identity:
    """The declared environment of a profile.

    Fields left as ``auto`` or ``None`` are derived by the identity layer from
    the host and the exit IP. A field set by the caller is a constraint, not a
    suggestion: a contradiction is an error unless ``allow_incoherent`` is set.
    """

    schema: int = 1
    seed: str | None = None
    os: str = "auto"
    arch: str = "auto"
    chrome_major: int | None = None
    locale: str | None = None
    languages: tuple[str, ...] = ()
    timezone: str | None = None
    proxy: str | ProxySpec | None = None
    webrtc: str = "proxy"
    canvas: str = "stable"
    audio: str = "stable"
    allow_incoherent: bool = False


@dataclass(frozen=True, slots=True)
class Profile:
    """A named identity plus its persistent user-data directory."""

    name: str
    root: Path
    identity: Identity = field(default_factory=Identity)
    persistent: bool = True

    @property
    def path(self) -> Path:
        return self.root / self.name

    @property
    def user_data_dir(self) -> Path:
        return self.path / "Chrome"

    @property
    def identity_path(self) -> Path:
        return self.path / "identity.json"

    @property
    def meta_path(self) -> Path:
        return self.path / "meta.json"

    @property
    def lock_path(self) -> Path:
        return self.path / ".lock"


@dataclass(frozen=True, slots=True)
class Capabilities:
    """What this browser instance can actually do."""

    transport: str = "pipe"
    headful: bool = True
    os_input: bool = False
    gpu_renderer: str | None = None
    renderer_class: str = "unknown"
    chrome_version: str = ""
    persistent: bool = True
    geo: bool = False


@dataclass(slots=True)
class Policy:
    """Guardrails for a task run."""

    allow_domains: tuple[str, ...] = ()
    deny_domains: tuple[str, ...] = ()
    max_actions: int | None = None
    max_duration: float | None = None
    on_challenge: str = "raise"
