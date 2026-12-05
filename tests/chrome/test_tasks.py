"""Task runner flows against a real page, repeated for stability."""

from __future__ import annotations

import asyncio
import os
from urllib.parse import quote

import pytest

from zealium import Policy, Zealium
from zealium.agent import RunOptions, Step, TaskRunner, TaskSpec, detect
from zealium.errors import PolicyViolation

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]

HTML = """<!doctype html><html><body>
<label for="email">Email</label>
<input id="email">
<button id="login"
  onclick="document.querySelector('#status').textContent =
    'ok:' + document.querySelector('#email').value">Login</button>
<p id="status">idle</p>
<button id="more"
  onclick="document.querySelector('#results').textContent = 'gamma'">More</button>
<div id="results">alpha</div>
</body></html>"""

URL = "data:text/html," + quote(HTML)
ROUNDS = 20


async def _run(browser, runner: TaskRunner, task: TaskSpec):
    page = await browser.new_page()
    try:
        return await runner.run(page, task)
    finally:
        await page.close()


def test_eight_flows_twenty_runs(tmp_path) -> None:
    async def scenario() -> None:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            browser = await engine.open(engine.profile("flows"), headless=True)
            runner = TaskRunner(checkpoint_dir=tmp_path / "checkpoints")
            try:
                login = TaskSpec(
                    "login",
                    (
                        Step("goto", url=URL),
                        Step("fill", role="textbox", name="Email", value="a@b"),
                        Step("click", role="button", name="Login"),
                        Step("extract", css="#status", key="status"),
                    ),
                )
                more = TaskSpec(
                    "more",
                    (
                        Step("goto", url=URL),
                        Step("click", role="button", name="More"),
                        Step("extract", css="#results", key="results"),
                    ),
                )
                waited = TaskSpec(
                    "waited",
                    (
                        Step("goto", url=URL),
                        Step("wait", text="More"),
                        Step("extract", css="#results", key="results"),
                    ),
                )
                css = TaskSpec(
                    "css",
                    (
                        Step("goto", url=URL),
                        Step("click", css="#more"),
                        Step("extract", css="#results", key="results"),
                    ),
                )
                evaluated = TaskSpec(
                    "evaluated",
                    (
                        Step("goto", url=URL),
                        Step("fill", role="textbox", name="Email", value="a@b"),
                        Step("eval", value="document.querySelector('#email').value", key="evaluated"),
                    ),
                )
                for _ in range(ROUNDS):
                    result = await _run(browser, runner, login)
                    assert result.values["status"] == "ok:a@b"
                    result = await _run(browser, runner, more)
                    assert result.values["results"] == "gamma"
                    result = await _run(browser, runner, waited)
                    assert result.values["results"] == "alpha"
                    result = await _run(browser, runner, css)
                    assert result.values["results"] == "gamma"
                    result = await _run(browser, runner, evaluated)
                    assert result.values["evaluated"] == "a@b"

                denied = TaskSpec("denied", (Step("goto", url="https://example.com"),))
                denied_runner = TaskRunner(policy=Policy(deny_domains=("example.com",)))
                page = await browser.new_page()
                try:
                    with pytest.raises(PolicyViolation):
                        await denied_runner.run(page, denied)
                    await page.goto(URL, wait="load")
                    await page.evaluate(
                        "document.body.insertAdjacentHTML('beforeend',"
                        " '<script src=\"https://challenges.cloudflare.com/turnstile.js\"></script>')"
                    )
                    challenge = await detect(page)
                    assert challenge is not None
                    assert challenge.vendor == "cloudflare"
                finally:
                    await page.close()

                resume = TaskSpec(
                    "resume",
                    (
                        Step("goto", url=URL),
                        Step("extract", css="#results", key="results"),
                    ),
                )
                page = await browser.new_page()
                try:
                    await runner.run(page, resume, RunOptions(stop_after=1))
                    result = await runner.resume(page, resume)
                    assert result.values["results"] == "alpha"
                finally:
                    await page.close()
            finally:
                await browser.close()

    asyncio.run(scenario())
