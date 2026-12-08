"""Small multi-step form helper: fill fields in order, then submit."""

from __future__ import annotations

from typing import Any


async def fill_form(
    page: Any,
    fields: list[tuple[str, str]],
    *,
    submit: str | None = None,
) -> None:
    """Fill each CSS field in order, checking focus, then click submit."""

    if not fields:
        raise ValueError("a form needs at least one field")
    for css, value in fields:
        locator = page.locator(css)
        await locator.fill(value)
        focused = await page.evaluate_isolated(
            "document.activeElement === document.querySelector(" + repr(css) + ")"
        )
        if not focused:
            raise ValueError(f"field {css!r} did not take focus")
    if submit is not None:
        await page.locator(submit).click()
