"""Frames and frame-scoped evaluation."""

from __future__ import annotations

from typing import Any

from ..agent.locator import Locator, Query
from ..agent.observe import Snapshot, observe


class Frame:
    """A child frame addressable for isolated-world evaluation."""

    def __init__(
        self,
        page: Any,
        frame_id: str,
        url: str = "",
        name: str = "",
        session: Any | None = None,
    ) -> None:
        self._page = page
        self.id = frame_id
        self.url = url
        self.name = name
        self.session = session

    def __repr__(self) -> str:
        return f"Frame(id={self.id!r}, url={self.url!r}, name={self.name!r})"

    def get_by_role(self, role: str, *, name: str | None = None, exact: bool = False) -> Locator:
        return Locator(self, Query(role=role, name=name, exact=exact))

    def get_by_text(self, text: str, *, exact: bool = False) -> Locator:
        return Locator(self, Query(text=text, exact=exact))

    def locator(self, css: str) -> Locator:
        return Locator(self, Query(css=css))

    async def snapshot(self) -> Snapshot:
        return await observe(self)

    @property
    def human(self) -> "FrameHuman":
        if getattr(self, "_human", None) is None:
            self._human = FrameHuman(self)
        return self._human

    async def _offset(self) -> tuple[float, float]:
        result = await self._page._session.send("DOM.getFrameOwner", {"frameId": self.id})
        model = await self._page._session.send(
            "DOM.getBoxModel", {"backendNodeId": int(result["backendNodeId"])}
        )
        quad = model["model"]["content"]
        xs = [float(value) for value in quad[0::2]]
        ys = [float(value) for value in quad[1::2]]
        return min(xs), min(ys)

    async def evaluate_isolated(self, expression: str) -> Any:
        """Evaluate in an isolated world scoped to this frame."""

        if self.session is not None:
            return await self._page.evaluate_isolated_on_session(
                self.session, self.id, expression
            )
        return await self._page.evaluate_isolated_in_frame(self.id, expression)


class FrameHuman:
    """Human input wrapper that translates frame coordinates to the page."""

    def __init__(self, frame: Frame) -> None:
        self._frame = frame

    async def click(self, x: float, y: float) -> None:
        offset_x, offset_y = await self._frame._offset()
        await self._frame._page.human.click(offset_x + x, offset_y + y)

    async def type_text(self, text: str) -> None:
        await self._frame._page.human.type_text(text)

    async def clear(self) -> None:
        await self._frame._page.human.clear()
