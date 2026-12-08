# API

The public surface is small on purpose. Everything else is an implementation detail.

## Zealium

```python
Zealium(*, profiles_dir="~/.zealium", executable=None, transport="pipe", debug=False, geo=None)
```

- `profile(name, identity=None) -> Profile`
- `async open(profile, *, headless=False, input="cdp", policy=None) -> Browser`
- `async close()`

`input="x11"` requires a live X display and raises `Unsupported` otherwise.

## Browser

- `profile`, `identity`, `host`, `capabilities`, `version`, `pages`
- `async new_page(url=None, *, wait="load") -> Page`
- `async close()`

## Page

- `async goto(url, *, wait="load", timeout=30)`
- `async evaluate(expression)`
- `async evaluate_isolated(expression)`
- `async title()`, `async url()`, `async content()`
- `async snapshot() -> Snapshot`
- `async ax_snapshot() -> list[dict]` (raw accessibility nodes, including closed shadow DOM)
- `async start_har() -> HarRecorder`, `async stop_har() -> dict` (HAR 1.2 log)
- `async frames() -> list[Frame]` (local frames and nested OOPIFs)
- `async evaluate_isolated_in_frame(frame_id, expression)`
- `get_by_role(role, *, name=None, exact=False) -> Locator`
- `get_by_text(text, *, exact=False) -> Locator`
- `locator(css) -> Locator`
- `async find(*, role=None, name=None, text=None, css=None) -> Match`
- `human` (`HumanInput` or `X11Input`): `move_to`, `click`, `type_text`, `scroll`, `clear`
- `async close()`

## Locator

`count`, `nth`, `click`, `fill`, `set_input_files`, `text_content`, `wait_for`.

## Frame

`get_by_role`, `get_by_text`, `locator`, `snapshot`, `human`, `goto`, `set_input_files` and `evaluate_isolated`. Locators inside a frame resolve and click with coordinates translated to the top page, including first-level and nested cross-site OOPIFs.

A locator that matches several nodes raises `LocatorError`; use `nth()` deliberately.

`find()` tries the queries it was given and ranks role matches (1.0) above text (0.85) and css (0.6). It returns a `Match` with the node, the winning strategy and the score, and raises `LocatorError` when no query matches or one query is ambiguous.

## Tasks

`Step(action, ...)`, `TaskSpec(name, steps)`, `TaskRunner(checkpoint_dir=...)`.

Actions: `goto`, `click`, `fill`, `wait`, `extract`, `eval`. The runner writes a checkpoint after every step and `resume()` continues from it.

## Protocols

`zealium.protocols.Solver`, `SolveResult`, `ProxyProvider`. Implement them in your own package and pass the instance in; the core imports no vendor.

## Types

`Identity`, `Profile`, `Policy`, `ProxySpec`, `Capabilities` in `zealium.types`.

## Errors

All errors extend `ZealiumError`: `LaunchError`, `TransportError`, `TargetClosed`, `Timeout`, `CdpError`, `ForbiddenCommand`, `ForbiddenFlag`, `ProfileLocked`, `ProfileError`, `InstallError`, `IdentityConflict`, `ProxyError`, `Unsupported`, `PolicyViolation`, `LocatorError`, `DetectionChallenge`.
