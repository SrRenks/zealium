"""Task running with checkpoints.

A task is a list of explicit steps. The runner records where it stopped after
every step, so a crash or a restart can continue from the recorded step instead
of repeating the whole flow.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..errors import DetectionChallenge, PolicyViolation
from ..types import Policy
from .challenge import detect as detect_challenge
from .guardrail import ensure_allowed


@dataclass(frozen=True, slots=True)
class Step:
    action: str
    url: str | None = None
    role: str | None = None
    name: str | None = None
    text: str | None = None
    css: str | None = None
    value: str | None = None
    state: str = "load"
    key: str | None = None


@dataclass(frozen=True, slots=True)
class TaskSpec:
    name: str
    steps: tuple[Step, ...]


@dataclass(frozen=True, slots=True)
class StepResult:
    index: int
    action: str
    ok: bool
    detail: str


@dataclass(slots=True)
class RunOptions:
    start: int = 0
    stop_after: int | None = None
    values: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True)
class TaskResult:
    task: str
    results: list[StepResult]
    values: dict[str, str]


class TaskRunner:
    """Executes a task and writes a checkpoint after each step."""

    def __init__(
        self,
        *,
        checkpoint_dir: Path | None = None,
        policy: Policy | None = None,
        limiter: object | None = None,
    ) -> None:
        self._dir = Path(checkpoint_dir) if checkpoint_dir else None
        self._policy = policy or Policy()
        self._limiter = limiter

    async def run(self, page: Any, task: TaskSpec, options: RunOptions | None = None) -> TaskResult:
        options = options or RunOptions()
        values = dict(options.values)
        results: list[StepResult] = []
        total = len(task.steps)
        limit = total if options.stop_after is None else min(total, options.start + options.stop_after)
        for index in range(options.start, limit):
            step = task.steps[index]
            try:
                detail = await self._execute(page, step, values)
                results.append(StepResult(index=index, action=step.action, ok=True, detail=detail))
            except Exception as exc:
                results.append(StepResult(index=index, action=step.action, ok=False, detail=str(exc)))
                raise
            finally:
                await self._checkpoint(task, index, page, values)
        return TaskResult(task=task.name, results=results, values=values)

    async def resume(self, page: Any, task: TaskSpec) -> TaskResult:
        checkpoint = self._path(task)
        if checkpoint is None or not checkpoint.is_file():
            raise ValueError(f"no checkpoint for task {task.name!r}")
        payload = json.loads(checkpoint.read_text(encoding="utf-8"))
        if payload.get("task") != task.name:
            raise ValueError("checkpoint belongs to a different task")
        if payload.get("url"):
            await page.goto(str(payload["url"]), wait="load")
        storage = payload.get("storage") or {}
        if storage:
            await page.restore_storage(
                cookies=storage.get("cookies"),
                local=storage.get("local"),
                session=storage.get("session"),
            )
        options = RunOptions(
            start=int(payload.get("step", -1)) + 1,
            values={str(key): str(value) for key, value in (payload.get("values") or {}).items()},
        )
        return await self.run(page, task, options)

    async def _execute(self, page: Any, step: Step, values: dict[str, str]) -> str:
        if step.action == "goto":
            return await self._goto(page, step)
        if step.action == "click":
            await self._locator(page, step).click()
            return "clicked"
        if step.action == "fill":
            await self._locator(page, step).fill(step.value or "")
            return "filled"
        if step.action == "wait":
            await self._wait(page, step)
            return "waited"
        if step.action == "extract":
            text = await self._locator(page, step).text_content()
            values[step.key or f"step{len(values)}"] = text
            return text
        if step.action == "eval":
            value = str(await page.evaluate(step.value or ""))
            if step.key:
                values[step.key] = value
            return value
        raise PolicyViolation(f"unknown step action {step.action!r}")

    async def _goto(self, page: Any, step: Step) -> str:
        if not step.url:
            raise PolicyViolation("goto step has no url")
        ensure_allowed(step.url, self._policy)
        if self._limiter is not None:
            await self._limiter.acquire(step.url)
        await page.goto(step.url, wait=step.state)
        challenge = await detect_challenge(page)
        if challenge is not None and self._policy.on_challenge == "raise":
            raise DetectionChallenge(
                f"{challenge.vendor} challenge detected",
                context={"vendor": challenge.vendor, "url": challenge.url},
            )
        return step.url

    async def _wait(self, page: Any, step: Step) -> None:
        if step.role or step.text or step.css:
            await self._locator(page, step).wait_for()
            return
        await page.wait_for(step.state)

    def _locator(self, page: Any, step: Step):
        if step.css:
            return page.locator(step.css)
        if step.role:
            return page.get_by_role(step.role, name=step.name)
        if step.text:
            return page.get_by_text(step.text)
        raise PolicyViolation("step needs a role, text or css target")

    async def _checkpoint(self, task: TaskSpec, index: int, page: Any, values: dict[str, str]) -> None:
        path = self._path(task)
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "task": task.name,
            "step": index,
            "url": await page.url(),
            "values": values,
            "storage": await _storage(page),
            "created_at": time.time(),
        }
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        temporary.replace(path)

    def _path(self, task: TaskSpec) -> Path | None:
        if self._dir is None:
            return None
        return self._dir / f"{task.name}.json"


async def _storage(page: Any) -> dict[str, Any]:
    try:
        state = await page.storage_state()
        return {"cookies": await page.cookies(), **state}
    except Exception:
        return {}
