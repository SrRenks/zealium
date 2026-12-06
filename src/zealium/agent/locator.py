"""Locators: role, name, text and CSS resolved against the live page.

Resolution polls the page instead of assuming it is ready. A strict locator that
matches two nodes raises, so an ambiguous action cannot silently pick one.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, replace
from typing import Any

from ..errors import LocatorError
from .observe import Node, Snapshot, observe

_CSS_SCRIPT = r"""
((selector) => {
  return Array.from(document.querySelectorAll(selector)).map((element) => {
    const rect = element.getBoundingClientRect();
    return {
      ref: selector,
      text: (element.innerText || '').trim().slice(0, 200),
      x: Math.round(rect.x),
      y: Math.round(rect.y),
      width: Math.round(rect.width),
      height: Math.round(rect.height)
    };
  });
})
"""

_BOX_SCRIPT = r"""
((selector) => {
  const element = document.querySelector(selector);
  if (!element) return null;
  element.scrollIntoView({block: 'center'});
  const rect = element.getBoundingClientRect();
  return {x: rect.x, y: rect.y, width: rect.width, height: rect.height};
})
"""


@dataclass(frozen=True, slots=True)
class Query:
    """What to look for on the page."""

    role: str | None = None
    name: str | None = None
    text: str | None = None
    css: str | None = None
    exact: bool = False
    index: int | None = None


@dataclass(frozen=True, slots=True)
class Match:
    """The winning node, the strategy that found it and its score."""

    node: Node
    strategy: str
    score: float


class Locator:
    """A deferred query for one or more page controls."""

    def __init__(self, page: Any, query: Query, fallback: "Locator | None" = None) -> None:
        self._page = page
        self._query = query
        self._fallback = fallback

    def nth(self, index: int) -> "Locator":
        return Locator(self._page, replace(self._query, index=index), self._fallback)

    def or_(self, fallback: "Locator") -> "Locator":
        """Use another locator when this one matches nothing."""

        return Locator(self._page, self._query, fallback)

    @property
    def _role(self) -> str | None:
        return self._query.role

    @property
    def _name(self) -> str | None:
        return self._query.name

    @property
    def _text(self) -> str | None:
        return self._query.text

    @property
    def _css(self) -> str | None:
        return self._query.css

    @property
    def _exact(self) -> bool:
        return self._query.exact

    @property
    def _index(self) -> int | None:
        return self._query.index

    async def count(self) -> int:
        return len(await self._resolve())

    async def snapshot(self) -> Snapshot:
        return await observe(self._page)

    async def click(self, *, timeout: float = 10.0) -> None:
        node = await self._one(timeout)
        box = await self._box(node)
        await self._page.human.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)

    async def fill(self, value: str, *, timeout: float = 10.0) -> None:
        node = await self._one(timeout)
        box = await self._box(node)
        await self._page.human.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        if hasattr(self._page.human, "clear"):
            await self._page.human.clear()
        else:
            await self._page.evaluate_isolated(
                f"(() => {{ const el = document.querySelector({json.dumps(node.ref)});"
                " if (el) { el.value = ''; el.dispatchEvent(new Event('input', {bubbles: true})); } })()"
            )
        await self._page.human.type_text(value)

    async def set_input_files(self, *paths: str, timeout: float = 10.0) -> None:
        """Point a file input at one or more local paths."""

        node = await self._one(timeout)
        await self._page.set_input_files(node.ref, [str(path) for path in paths])

    async def text_content(self) -> str:
        node = await self._one(10.0)
        return node.text

    async def wait_for(self, *, timeout: float = 10.0) -> Node:
        return await self._one(timeout)

    async def _one(self, timeout: float) -> Node:
        deadline = asyncio.get_running_loop().time() + timeout
        while True:
            nodes = await self._resolve()
            if nodes:
                if self._index is not None:
                    if self._index >= len(nodes):
                        raise LocatorError(
                            f"locator has {len(nodes)} matches, index {self._index} is out of range"
                        )
                    return nodes[self._index]
                if len(nodes) > 1:
                    raise LocatorError(
                        "locator matched several nodes; use nth() or a stricter locator",
                        context={"matches": [node.name for node in nodes]},
                    )
                return nodes[0]
            if asyncio.get_running_loop().time() >= deadline:
                raise LocatorError(
                    "locator did not resolve",
                    context={
                        "role": self._role,
                        "name": self._name,
                        "text": self._text,
                        "css": self._css,
                    },
                )
            await asyncio.sleep(0.1)

    async def _resolve(self) -> list[Node]:
        nodes = await self._resolve_primary()
        if nodes:
            return nodes
        if self._fallback is not None:
            return await self._fallback._resolve()
        return []

    async def _resolve_primary(self) -> list[Node]:
        if self._css is not None:
            raw = await self._page.evaluate_isolated(f"({_CSS_SCRIPT})({json.dumps(self._css)})")
            return [
                Node(
                    ref=str(item["ref"]),
                    role="",
                    name="",
                    text=str(item["text"]),
                    tag="",
                    x=int(item["x"]),
                    y=int(item["y"]),
                    width=int(item["width"]),
                    height=int(item["height"]),
                )
                for item in raw or []
            ]
        snapshot = await observe(self._page)
        return list(
            snapshot.find(
                role=self._role,
                name=self._name,
                text=self._text,
                exact=self._exact,
            )
        )

    async def _box(self, node: Node) -> dict[str, float]:
        box = await self._page.evaluate_isolated(f"({_BOX_SCRIPT})({json.dumps(node.ref)})")
        if not box:
            raise LocatorError("node disappeared before the action", context={"ref": node.ref})
        return box
