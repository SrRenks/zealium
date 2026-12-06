"""Page observation: the interactive nodes a person could act on.

The snapshot is a read-only view. It returns a CSS reference for each visible
control, its role, its accessible name and its box, so locators and agents can
work from what the page shows instead of guessing selectors.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SNAPSHOT_SCRIPT = r"""
(() => {
  const roleFor = (element) => {
    const explicit = element.getAttribute('role');
    if (explicit) return explicit;
    const tag = element.tagName.toLowerCase();
    if (tag === 'button') return 'button';
    if (tag === 'a') return 'link';
    if (tag === 'select') return 'combobox';
    if (tag === 'textarea') return 'textbox';
    if (tag === 'input') {
      const type = (element.type || 'text').toLowerCase();
      if (type === 'checkbox') return 'checkbox';
      if (type === 'radio') return 'radio';
      if (type === 'submit' || type === 'button') return 'button';
      return 'textbox';
    }
    if (/^h[1-6]$/.test(tag)) return 'heading';
    if (tag === 'li') return 'listitem';
    return tag;
  };
  const nameFor = (element) => {
    const aria = element.getAttribute('aria-label');
    if (aria) return aria.trim();
    const labelled = element.labels && element.labels.length ? element.labels[0].innerText : '';
    if (labelled) return labelled.trim();
    if (element.placeholder) return element.placeholder.trim();
    if (element.alt) return element.alt.trim();
    const text = (element.innerText || element.value || '').trim();
    return text.slice(0, 120);
  };
  const pathFor = (element) => {
    const parts = [];
    let node = element;
    while (node && node.nodeType === 1 && node !== document.documentElement) {
      let part = node.tagName.toLowerCase();
      if (node.id) {
        part += '#' + CSS.escape(node.id);
        parts.unshift(part);
        break;
      }
      const parent = node.parentElement;
      if (parent) {
        part += ':nth-child(' + (Array.from(parent.children).indexOf(node) + 1) + ')';
      }
      parts.unshift(part);
      node = node.parentElement;
    }
    return parts.join(' > ');
  };
  const selector = 'a, button, input, select, textarea, [role], [contenteditable=""], h1, h2, h3, h4, h5, h6';
  const nodes = [];
  for (const element of document.querySelectorAll(selector)) {
    const rect = element.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) continue;
    const style = getComputedStyle(element);
    if (style.visibility === 'hidden' || style.display === 'none') continue;
    nodes.push({
      ref: pathFor(element),
      role: roleFor(element),
      name: nameFor(element),
      text: (element.innerText || '').trim().slice(0, 200),
      tag: element.tagName.toLowerCase(),
      x: Math.round(rect.x),
      y: Math.round(rect.y),
      width: Math.round(rect.width),
      height: Math.round(rect.height),
      value: element.value !== undefined ? String(element.value) : null
    });
  }
  return nodes;
})()
"""


@dataclass(frozen=True, slots=True)
class Node:
    ref: str
    role: str
    name: str
    text: str
    tag: str
    x: int
    y: int
    width: int
    height: int
    value: str | None = None


@dataclass(frozen=True, slots=True)
class Snapshot:
    nodes: tuple[Node, ...]

    def find(
        self,
        *,
        role: str | None = None,
        name: str | None = None,
        text: str | None = None,
        exact: bool = False,
    ) -> tuple[Node, ...]:
        matches = []
        for node in self.nodes:
            if role is not None and node.role.lower() != role.lower():
                continue
            if name is not None and not _matches(node.name, name, exact):
                continue
            if text is not None and not _matches(node.text, text, exact):
                continue
            matches.append(node)
        return tuple(matches)


def _matches(value: str, wanted: str, exact: bool) -> bool:
    left = value.strip().lower()
    right = wanted.strip().lower()
    return left == right if exact else right in left


def parse_nodes(raw: Any) -> tuple[Node, ...]:
    nodes = []
    for item in raw or []:
        nodes.append(
            Node(
                ref=str(item["ref"]),
                role=str(item["role"]),
                name=str(item["name"]),
                text=str(item["text"]),
                tag=str(item["tag"]),
                x=int(item["x"]),
                y=int(item["y"]),
                width=int(item["width"]),
                height=int(item["height"]),
                value=item.get("value"),
            )
        )
    return tuple(nodes)


async def observe(page: Any) -> Snapshot:
    raw = await page.evaluate_isolated(SNAPSHOT_SCRIPT)
    return Snapshot(nodes=parse_nodes(raw))
