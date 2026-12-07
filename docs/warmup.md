# Warm-up

Warm-up is an explicit list of pages to visit, with a dwell and a scroll budget for each. It never edits cookie timestamps, never imports a real profile and never fabricates history.

```python
from zealium.warmup import WarmupPlan, WarmupSite, run_warmup

plan = WarmupPlan(
    sites=(
        WarmupSite("https://news.example/", dwell=4.0, scroll_steps=3),
        WarmupSite("https://shop.example/", dwell=3.0, scroll_steps=2),
    ),
    rest=2.0,
)
report = await run_warmup(page, plan)
```

The report contains, for each site, the URL, dwell, scroll count and storage counts observed after the visit, plus before/after totals for the final page and the real elapsed time. Counts are `cookies`, `local` and `session`; `-1` means the document denied access, for example a blank page.

## Rules

- The plan must have at least one HTTP(S) site, dwell at most 60 seconds and at most 20 scroll steps.
- Time is real elapsed time. Nothing is backdated.
- The report proves what the session produced; it is not a trust score.
- Warm-up does not import cookies, visit customer targets or solve challenges.
- A challenge stops the task through the existing detector, not through a solver.

## Limits

The loopback test proves the mechanics and storage growth. It does not prove that a real site treats a warmed profile differently; that requires a real target and a proxy, both asset-gated.
