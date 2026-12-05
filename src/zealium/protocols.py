"""Public extension protocols.

The core never imports a vendor implementation. A solver, a proxy provider or a
planner implements the protocol in its own package and is passed in explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from .types import ProxySpec


@dataclass(frozen=True, slots=True)
class SolveResult:
    """The outcome of an external challenge solve."""

    token: str | None = None
    cookies: dict[str, str] = field(default_factory=dict)
    solved_at: float = 0.0


class Solver(Protocol):
    """Solve one challenge, or return a result without a token."""

    async def solve(self, challenge: Any, page: Any) -> SolveResult: ...


class ProxyProvider(Protocol):
    """Hand out a proxy for a profile and hear back whether it worked."""

    async def acquire(self, profile_name: str) -> ProxySpec: ...

    async def report(self, proxy: ProxySpec, ok: bool) -> None: ...
