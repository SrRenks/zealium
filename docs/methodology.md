# Benchmark methodology

This is a pilot design for a repeated head-to-head run. It does not claim the power of a vendor study.

## Primary endpoint

The scenario pass rate on the local enterprise page, 14 checks with 12 applicable in headless. A higher rate is better. `pointer` and `taskbar` are environment checks; they are reported but the applicable denominator is 12.

Secondary endpoints: CreepJS like-headless percentage and the rebrowser green count. Both are public pages that can change without notice.

## Block design

One block runs every tool once, in a fixed order:

1. Zealium
2. Playwright
3. Patchright
4. nodriver
5. Camoufox

Each tool gets its own virtual environment, the same Chrome binary, the same window, screen and Vulkan flags, and the same exit. The Chrome and page versions are recorded once per run. Camoufox is Firefox and is not comparable on the Chromium-shaped checks.

The pilot uses N=3 blocks. Randomising the order and interleaving arms across blocks is a later design; with three blocks the interval width dominates any order effect.

## Statistics

- Percentile bootstrap over trials, 5000 resamples, fixed seed, 95 percent interval, applied to the mean.
- Paired differences against Zealium use the same trial index, then the same bootstrap.
- No p-values are reported. With N=3 they would mislead.
- Intervals are descriptive, not confirmatory.

## Exclusions and invalidation

- An arm that errors is excluded from that endpoint for that trial and the error is recorded.
- A block whose renderer falls back to software is flagged `gpu_ok=false` and reported separately.
- No block is dropped after seeing its result.

## What this cannot support

- A winner claim between close arms.
- A vendor pass prediction.
- A server-side visibility claim; the exit is direct and no proxy is used.
- A claim that public detector pages are stable.

## Pre-registration

The endpoints, order, N and interval method above are fixed before the run. Any later change is a new run, recorded as such.

## Reproduce

```text
python3 benchmarks/compare/run.py --tools zealium playwright patchright nodriver camoufox --trials 3 --public --out benchmarks/compare/results/2026-12-07-m2.json
python3 benchmarks/compare/analyze.py benchmarks/compare/results/2026-12-07-m2.json
```
