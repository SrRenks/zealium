"""Deprecated 0.1 compatibility layer.

The old API was synchronous and assumed one tab and one global browser. This
shim keeps those scripts running while the new engine does the work, and warns
on construction. It is removed in 2.0.
"""

from __future__ import annotations

import asyncio
import os
import threading
import warnings
from typing import Any

from .api.zealium import Zealium as _Engine


class _Loop:
    """A private event loop for the synchronous calls."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()

    def call(self, coroutine: Any) -> Any:
        return asyncio.run_coroutine_threadsafe(coroutine, self.loop).result()

    def close(self) -> None:
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(timeout=2)
        self.loop.close()


class _LegacyTab:
    def __init__(self, page: Any, loop: _Loop) -> None:
        self._page = page
        self._loop = loop

    def call_method(self, method: str, **params: Any) -> Any:
        return self._loop.call(self._page._session.send(method, params))

    def stop(self) -> None:
        self._loop.call(self._page.close(ignore=True))


class _LegacyHuman:
    def __init__(self, page: Any, loop: _Loop) -> None:
        self._page = page
        self._loop = loop

    def type_text(self, text: str, typing_speed: float = 1.0) -> None:
        self._loop.call(self._page.human.type_text(text))

    def click(self, x: int, y: int) -> None:
        self._loop.call(self._page.human.click(x, y))

    def scroll(self) -> None:
        self._loop.call(self._page.human.scroll(120))

    def move_mouse(self, start_x: int, start_y: int, end_x: int, end_y: int, steps: int = 20) -> None:
        self._loop.call(self._page.human.move_to(end_x, end_y))


class Zealium:
    """The 0.1 facade, mapped onto the new engine."""

    def __init__(
        self,
        browser: str = "chrome",
        chrome_path: str | None = None,
        profiles_dir: str | None = None,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        warnings.warn(
            "zealium.legacy is deprecated; use zealium.Zealium and the Page API",
            DeprecationWarning,
            stacklevel=2,
        )
        _ = (browser, args, kwargs)
        self._loop = _Loop()
        self._engine = _Engine(profiles_dir=profiles_dir or "~/.zealium", executable=chrome_path)
        self._browser = None
        self._page = None

    def launch(self) -> "Zealium":
        profile = self._engine.profile("legacy")
        headless = not bool(os.environ.get("DISPLAY"))
        self._browser = self._loop.call(self._engine.open(profile, headless=headless))
        self._page = self._loop.call(self._browser.new_page())
        return self

    @property
    def tab(self) -> _LegacyTab:
        self._require_page()
        return _LegacyTab(self._page, self._loop)

    @property
    def human(self) -> _LegacyHuman:
        self._require_page()
        return _LegacyHuman(self._page, self._loop)

    def close(self) -> None:
        if self._browser is not None:
            self._loop.call(self._browser.close())
            self._browser = None
        self._loop.call(self._engine.close())
        self._loop.close()

    def _require_page(self) -> None:
        if self._page is None:
            raise RuntimeError("call launch() before using tab or human")
