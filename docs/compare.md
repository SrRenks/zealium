# Five-tool head-to-head benchmark

Run on 2026-12-07, headless, direct exit, Chrome for Testing 158.0.8127.107. Raw data is [benchmarks/compare/results/2026-12-07-headtohead.json](../benchmarks/compare/results/2026-12-07-headtohead.json). IPs are redacted.

This run replaces the 2026-12-06 table. The earlier Playwright and Patchright arms defined `BENCH_ARGS` with the GPU and screen flags but never passed them to `launch()` or `launch_persistent_context()`. Their SwiftShader renderer and lower scores were a harness bug, not tool behaviour. The arms now pass the flags, and every Chromium arm reports the AMD RADV renderer.

## Method

Each arm runs in its own virtual environment and visits three pages: a local enterprise scenario (14 checks, 12 applicable in headless), CreepJS and the rebrowser bot detector. Playwright, Patchright and nodriver receive the same Chrome binary, window, screen and Vulkan flags. Patchright uses its documented persistent-context mode. Camoufox is Firefox; it cannot share the Chrome binary or the Chromium-shaped checks, so it is reported separately.

| Tool | Version |
|---|---|
| Playwright | 1.65.3 |
| Patchright | 1.64.4 |
| nodriver | 0.50.99 |
| Camoufox | 0.5.9 |
| Zealium | 1.4.0 |

## Results

| Tool | Scenario | Failed scenario checks | CreepJS like / headless / stealth | Rebrowser green / red / yellow / n/a | Renderer |
|---|---|---|---|---|---|
| Zealium | 12/14 | pointer, taskbar | 44 / 0 / 0 | 16 / 2 / 1 / 1 | AMD RADV |
| Playwright | 10/14 | webdriver, headless_ua, webrtc_candidates, taskbar | 44 / 100 / 0 | 10 / 8 / 1 / 1 | AMD RADV |
| Patchright | 11/14 | headless_ua, webrtc_candidates, taskbar | 44 / 67 / 0 | 14 / 4 / 0 / 1 | AMD RADV |
| nodriver | 10/14 | headless_ua, webrtc_candidates, pointer, taskbar | 44 / 67 / 0 | 15 / 3 / 0 / 1 | AMD RADV |
| Camoufox | 10/14 | chrome_object, webgl_renderer, webrtc_candidates, taskbar | 19 / 0 / 0 | 15 / 1 / 0 / 4 | empty |

Camoufox is Firefox. `chrome_object`, the Chromium client-hint checks and the CDP-specific rebrowser rows are not comparable, so its row is reported separately and not ranked against the Chromium arms. Its WebGL renderer is empty in this headless run, and its fingerprint defaults vary between launches, so its like-headless number moved from the previous run.

The nodriver rebrowser row set had 19 rows rather than 20; `storagePartitioning` did not render in this run. Counts are reported as observed, not normalised.

## What the run shows

- Zealium remains the only Chromium arm at 0 percent CreepJS headless. Playwright reports 100; Patchright and nodriver report 67.
- Passing the GPU flags changed the picture. Patchright now scores 11/14, clears `webgl_renderer`, and its `storagePartitioning` check passes. The earlier SwiftShader conclusion is withdrawn.
- Vanilla Playwright still fails `webdriver`, `headless_ua` and `runtimeEnableLeak`, and reports 100 percent headless. It is the weakest Chromium arm on the detector pages.
- nodriver keeps the strongest rebrowser count in this run, 15 green, and shares the `mainWorldExecution` red with every Chromium arm.
- WebRTC is a policy difference: only Zealium passes `webrtc_candidates`, because it deliberately disables gathering. It is not a tool-quality win.
- `pointer` and `taskbar` are environment checks in headless. They are not part of a stealth score; the applicable scenario is 12 checks.

## What the numbers do not say

- This is one block, not ten. No confidence intervals, no repeatability claim.
- The exit is direct. No proxy, no reputation control, no server-side visibility.
- Camoufox cannot be matched on the Chromium fixture, and its defaults vary.
- A higher static score does not predict a vendor pass. The fixture is Chrome-shaped and partly encodes Zealium's own policy.
- The harness now records the renderer, the full check details and a `gpu_ok` flag, but the row set of public pages can change between runs; the row counts above are as observed.

## Next

M2 turns this into a paired N-block design with page hashes, confidence intervals and rank probabilities. Until then, treat the table as a directional comparison, not a ranking.
