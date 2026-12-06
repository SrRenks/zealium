"""Frames and frame-scoped evaluation."""

from __future__ import annotations

from typing import Any


class Frame:
    """A child frame addressable for isolated-world evaluation."""

    def __init__(self, page: Any, frame_id: str, url: str = "", name: str = "") -> None:
        self._page = page
        self.id = frame_id
        self.url = url
        self.name = name

    def __repr__(self) -> str:
        return f"Frame(id={self.id!r}, url={self.url!r}, name={self.name!r})"

    async def evaluate_isolated(self, expression: str) -> Any:
        """Evaluate in an isolated world scoped to this frame."""

        return await self._page.evaluate_isolated_in_frame(self.id, expression)
