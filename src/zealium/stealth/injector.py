"""Stealth injection: patches registered before the first navigation.

The injector only forwards scripts to CDP. Whether a patch is justified is a
decision made by the registry and the doctor, not here. Document-start injection
is what makes a patch survive navigation; a patch applied after load does not.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from ..cdp.session import Session


@dataclass(frozen=True, slots=True)
class Patch:
    """One JavaScript source registered for document start."""

    id: str
    source: str


class Injector:
    """Registers patches on every target session before it navigates."""

    def __init__(self, patches: Sequence[Patch] = ()) -> None:
        self._patches = tuple(patches)

    @property
    def patches(self) -> tuple[Patch, ...]:
        return self._patches

    async def apply(self, session: Session) -> None:
        for patch in self._patches:
            await session.send(
                "Page.addScriptToEvaluateOnNewDocument",
                {"source": patch.source},
            )
