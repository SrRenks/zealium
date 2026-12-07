"""Explainable warm-up: visit pages, scroll, dwell, record what changed.

The plan is explicit and small. Warm-up never fabricates cookie ages or imports
a real profile; it records the elapsed time and the storage counts the session
actually produced.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

_STORAGE_SCRIPT = """
(() => {
  const count = (value) => {
    try {
      return value();
    } catch (error) {
      return -1;
    }
  };
  return {
    cookies: count(() => (document.cookie ? document.cookie.split(';').filter(Boolean).length : 0)),
    local: count(() => Object.keys(localStorage).length),
    session: count(() => Object.keys(sessionStorage).length),
  };
})()
"""


@dataclass(frozen=True, slots=True)
class WarmupSite:
    """One page the warm-up visits."""

    url: str
    dwell: float = 1.0
    scroll_steps: int = 2


@dataclass(frozen=True, slots=True)
class WarmupPlan:
    """An ordered, configurable warm-up."""

    sites: tuple[WarmupSite, ...]
    rest: float = 0.5


def validate(plan: WarmupPlan) -> None:
    """Reject a plan that could not run or would idle for hours."""

    if not plan.sites:
        raise ValueError("a warm-up plan needs at least one site")
    if not 0 <= plan.rest <= 60:
        raise ValueError("rest must be between 0 and 60 seconds")
    for site in plan.sites:
        if not site.url.startswith(("http://", "https://")):
            raise ValueError(f"warm-up URL must be http(s): {site.url!r}")
        if not 0 <= site.dwell <= 60:
            raise ValueError("dwell must be between 0 and 60 seconds")
        if not 0 <= site.scroll_steps <= 20:
            raise ValueError("scroll_steps must be between 0 and 20")


async def run_warmup(page: Any, plan: WarmupPlan) -> dict[str, Any]:
    """Run the plan and return storage counts before and after."""

    validate(plan)
    started = time.monotonic()
    before = await page.evaluate(_STORAGE_SCRIPT)
    visited: list[dict[str, Any]] = []
    for site in plan.sites:
        await page.goto(site.url)
        await page.human.read(minimum=site.dwell * 0.5, maximum=site.dwell)
        for _ in range(site.scroll_steps):
            await page.human.scroll(320)
            await page.human.read(minimum=0.05, maximum=0.15)
        storage = await page.evaluate(_STORAGE_SCRIPT)
        visited.append(
            {
                "url": site.url,
                "dwell": site.dwell,
                "scrolls": site.scroll_steps,
                "storage": storage,
            }
        )
        await page.human.read(minimum=plan.rest * 0.5, maximum=max(plan.rest, 0.01))
    after = await page.evaluate(_STORAGE_SCRIPT)
    return {
        "sites": visited,
        "before": before,
        "after": after,
        "elapsed_s": round(time.monotonic() - started, 2),
    }
