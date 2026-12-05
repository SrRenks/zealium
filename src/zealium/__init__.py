"""Zealium: a Chromium engine for coherent identities and autonomous behaviour.

The package root exports the public API only. Importing it starts nothing and
opens nothing; a browser is created explicitly through ``Zealium.open``.
"""

from ._version import __version__
from .api import Browser, Page, Zealium
from .errors import (
    CdpError,
    DetectionChallenge,
    ForbiddenCommand,
    ForbiddenFlag,
    IdentityConflict,
    LaunchError,
    LocatorError,
    PolicyViolation,
    ProfileError,
    ProfileLocked,
    ProxyError,
    TargetClosed,
    Timeout,
    TransportError,
    Unsupported,
    ZealiumError,
)
from .types import Capabilities, Identity, Policy, Profile, ProxySpec

__all__ = [
    "Browser",
    "Capabilities",
    "CdpError",
    "DetectionChallenge",
    "ForbiddenCommand",
    "ForbiddenFlag",
    "Identity",
    "IdentityConflict",
    "LaunchError",
    "LocatorError",
    "Page",
    "Policy",
    "PolicyViolation",
    "Profile",
    "ProfileError",
    "ProfileLocked",
    "ProxyError",
    "ProxySpec",
    "TargetClosed",
    "Timeout",
    "TransportError",
    "Unsupported",
    "Zealium",
    "ZealiumError",
    "__version__",
]
