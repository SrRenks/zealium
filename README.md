# Zealium

A Linux-first Chrome engine that drives a real browser over the Chrome DevTools pipe. No debug port, no Playwright, no pychrome. It resolves an identity that agrees with the machine and the exit geography, runs tasks, and measures what a page can actually see.

Status: 1.5.0. Linux x86_64 with Chrome stable. Windows and macOS are not supported in 1.0.

## Install

```bash
pip install zealium==1.5.0
zealium install          # optional: Chrome for Testing into ~/.zealium/browsers
export ZEALIUM_CHROME=/path/to/chrome
```

The installer verifies a SHA-256 when one is given, refuses unsafe archive paths and records the digest it observed.

## Quick start

```python
import asyncio
from zealium import Identity, Zealium

async def main():
    async with Zealium(profiles_dir="~/.zealium") as engine:
        profile = engine.profile("example", identity=Identity(locale="en-US"))
        browser = await engine.open(profile)
        try:
            page = await browser.new_page()
            await page.goto("https://example.com", wait="load")
            print(await page.title())
            print((await page.snapshot()).find(role="link")[:3])
        finally:
            await browser.close()

asyncio.run(main())
```

Locators work by role, accessible name, text or CSS:

```python
await page.get_by_role("button", name="Sign in").click()
await page.get_by_role("textbox", name="Email").fill("user@example.com")
```

Frame locators, profile health, warm-up plans and coherence checks are covered in `docs/`:

```python
from zealium.warmup import WarmupPlan, WarmupSite, run_warmup
report = await run_warmup(page, WarmupPlan(sites=(WarmupSite("https://example.com/"),)))
```

Tasks run explicit steps and write a checkpoint after each one:

```python
from zealium.agent import Step, TaskRunner, TaskSpec

task = TaskSpec("login", (
    Step("goto", url="https://example.com/login"),
    Step("fill", role="textbox", name="Email", value="user@example.com"),
    Step("click", role="button", name="Sign in"),
    Step("extract", css="#status", key="status"),
))
runner = TaskRunner(checkpoint_dir="checkpoints")
result = await runner.run(page, task)
```

## What it does

- Launches Chrome with a pipe transport, so no TCP debugging port exists and no automation flag is passed.
- Probes the running browser for the facts a page can see, resolves an identity from them and the exit geography, and refuses contradictions.
- Runs a loopback proxy relay that tunnels through an HTTP or SOCKS5 upstream with credentials, so proxy passwords never appear in argv.
- Injects nothing by default. The doctor proves the engine adds no signal of its own.
- Offers CDP input by default and an opt-in X11 backend for targets that inspect input provenance.
- Provides snapshots, locators, task checkpoints, guardrails and a bounded scheduler.

## What it does not do

- No bundled CAPTCHA solver. The `Solver` and `ProxyProvider` protocols let external implementations plug in; the core ships none.
- No Windows or macOS support in 1.0. The launcher refuses other platforms unless `ZEALIUM_ALLOW_UNSUPPORTED_OS=1`.
- No cookie or storage restore on task resume yet; the checkpoint records URL, step and extracted values.
- Headless is a tier, not a fingerprint claim. The doctor states the tier and skips signals that do not exist there.
- No patched Chromium build. The engine runs stock Chrome and patches nothing.

## Commands

```
zealium doctor --profile NAME [--headless] [--json]
zealium install [--dest DIR] [--channel stable] [--archive ZIP --sha256 HEX]
zealium profiles list
zealium version
```

The doctor serves a local page, reads twenty signals and compares them with the resolved identity. A failure exits non-zero.

## Documentation

- [docs/api.md](docs/api.md): public objects and protocols.
- [docs/migration-0.1.md](docs/migration-0.1.md): moving from the 0.1 wrapper.
- [docs/limitations.md](docs/limitations.md): what is measured and what is not.
- [docs/goals.md](docs/goals.md): the stage workflow and gates.
- [docs/stages/](docs/stages): per-stage reports.

## License

MIT.
