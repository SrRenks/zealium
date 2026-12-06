"""Public error hierarchy.

Every failure the engine can report has a type, a message a human can act on,
and a context mapping that carries the machine-readable detail (method, target,
vendor, attempt chain). Callers should never need to parse a message.
"""

from __future__ import annotations

from typing import Any


class ZealiumError(Exception):
    """Base class for every error raised by the engine."""

    def __init__(self, message: str, *, context: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.context: dict[str, Any] = dict(context or {})


class LaunchError(ZealiumError):
    """The browser could not be found, started, or handshaken."""


class TransportError(ZealiumError):
    """The CDP transport failed: closed pipe, malformed frame, oversized message."""


class TargetClosed(ZealiumError):
    """The page or browser died while a command was in flight."""


class Timeout(ZealiumError):
    """A command or wait exceeded its deadline."""


class CdpError(ZealiumError):
    """The browser answered a command with a protocol-level error."""

    def __init__(
        self,
        message: str,
        *,
        code: int | None = None,
        data: Any = None,
    ) -> None:
        super().__init__(message, context={"code": code, "data": data})
        self.code = code
        self.data = data


class ForbiddenCommand(ZealiumError):
    """A CDP domain that leaks automation state was requested."""


class ForbiddenFlag(ZealiumError):
    """A browser flag outside the engine allowlist was requested."""


class ProfileLocked(ZealiumError):
    """Another process holds the profile."""


class TlsError(ZealiumError):
    """A captured TLS handshake could not be parsed."""


class InstallError(ZealiumError):
    """A browser archive is missing, corrupt or unsafe to extract."""


class ProfileError(ZealiumError):
    """The profile directory or identity file is unusable."""


class IdentityConflict(ZealiumError):
    """The resolved identity contradicts the host or the exit IP."""


class ProxyError(ZealiumError):
    """The proxy relay or the upstream proxy failed."""


class Unsupported(ZealiumError):
    """A capability is not available on this host or in this build."""


class PolicyViolation(ZealiumError):
    """A guardrail stopped the action."""


class LocatorError(ZealiumError):
    """No candidate matched, or several matched a strict locator."""


class DetectionChallenge(ZealiumError):
    """A bot challenge was detected and the policy did not continue past it."""
