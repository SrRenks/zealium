# Three-trial pilot

Run on 2026-12-07, headless, direct exit, Chrome for Testing 158.0.8127.107. Raw data: `benchmarks/compare/results/2026-12-07-m2.json`. Method: [methodology.md](methodology.md).

## Results

| Tool | Scenario mean [95% CI] | CreepJS headless mean [95% CI] | Paired vs Zealium [95% CI] |
|---|---|---|---|
| Zealium | 0.929 [0.929, 0.929] | 0.0 [0.0, 0.0] | reference |
| Playwright | 0.714 [0.714, 0.714] | 100.0 [100.0, 100.0] | -0.215 [-0.215, -0.215] |
| Patchright | 0.786 [0.786, 0.786] | 67.0 [67.0, 67.0] | -0.143 [-0.143, -0.143] |
| nodriver | 0.714 [0.714, 0.714] | 67.0 [67.0, 67.0] | -0.215 [-0.215, -0.215] |
| Camoufox | 0.714 [0.714, 0.714] | 0.0 [0.0, 0.0] | -0.215 [-0.215, -0.215] |

## What the intervals mean

Every trial produced the same values, so the bootstrap interval has zero width. That is not precision: it means no variance was observed in three blocks. With N=3 the design cannot estimate run-to-run variability, and a zero-width interval should not be read as certainty.

The scenario is 14 checks with 12 applicable in headless. Zealium's only failure is `pointer`; `taskbar` now passes through the work-area configuration. The other Chromium arms still fail `taskbar` and `headless_ua`.

## Directional reading

- Zealium leads the scenario by 0.14 to 0.22 and is the only Chromium arm at 0 percent CreepJS headless.
- nodriver matches Zealium's rebrowser green count in some trials (16) and still reports 67 percent headless.
- Patchright is the closest Chromium arm at 0.786.
- Camoufox is Firefox; its row is not comparable on Chromium-specific checks and its display defaults varied across trials.

## Limits

- Three blocks, fixed order, no randomisation.
- No page hashing; public detector pages can change.
- Zero observed variance means the interval is not informative.
- No server-side visibility, no proxy, no residential exit.
- A higher static score does not predict a vendor pass.

## Reproduce

```text
python3 benchmarks/compare/run.py --tools zealium playwright patchright nodriver camoufox --trials 3 --public --out benchmarks/compare/results/2026-12-07-m2.json
python3 benchmarks/compare/analyze.py benchmarks/compare/results/2026-12-07-m2.json
```
