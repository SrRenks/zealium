"""Engine root: profile storage, browser launches, shutdown."""

from __future__ import annotations

from ..browser.launcher import Launcher
from ..browser.profile_store import ProfileStore
from ..errors import Unsupported
from ..human.wayland import ydotool_available
from ..human.x11 import x11_available
from ..network.geo import EnvGeoResolver, GeoResolver
from ..types import Identity, Policy, Profile
from .browser import Browser


class Zealium:
    """Owns profile storage and the browsers started from it."""

    def __init__(
        self,
        *,
        profiles_dir: str = "~/.zealium",
        executable: str | None = None,
        transport: str = "pipe",
        debug: bool = False,
        geo: GeoResolver | None = None,
    ) -> None:
        if transport != "pipe":
            raise Unsupported(
                "only the pipe transport is implemented; the port transport is debug-only",
                context={"transport": transport},
            )
        self._store = ProfileStore(profiles_dir)
        self._launcher = Launcher(executable)
        self._browsers: list[Browser] = []
        self._geo = geo or EnvGeoResolver()
        self.debug = debug

    @property
    def profiles_dir(self) -> str:
        return str(self._store.root)

    def profile(self, name: str, *, identity: Identity | None = None) -> Profile:
        """Return a profile handle, creating the stored identity when given."""

        profile = self._store.get(name, identity=identity)
        if not profile.path.exists():
            profile = self._store.create(name, identity=profile.identity)
        return profile

    async def open(
        self,
        profile: str | Profile,
        *,
        headless: bool = False,
        input: str = "cdp",
        policy: Policy | None = None,
    ) -> Browser:
        """Start a browser for a profile."""

        if input not in ("cdp", "x11", "wayland"):
            raise Unsupported(
                "input must be cdp, x11 or wayland",
                context={"input": input},
            )
        if input == "x11" and not x11_available():
            raise Unsupported(
                "X11 input was requested but no X display is available",
                context={"input": input},
            )
        if input == "wayland" and not ydotool_available():
            raise Unsupported(
                "Wayland input was requested but WAYLAND_DISPLAY or ydotool is missing",
                context={"input": input},
            )
        resolved = self.profile(profile) if isinstance(profile, str) else profile
        resolved = self._store.create(resolved.name, identity=resolved.identity)
        geo = await self._geo.resolve()
        browser = Browser(resolved, self._launcher, headless=headless, policy=policy, geo=geo)
        browser.input_backend = input
        await browser.start()
        self._browsers.append(browser)
        return browser

    async def close(self) -> None:
        for browser in list(self._browsers):
            await browser.close()
        self._browsers.clear()

    async def __aenter__(self) -> "Zealium":
        return self

    async def __aexit__(self, exc_type: object, exc: object, traceback: object) -> None:
        await self.close()
