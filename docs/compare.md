# Five-tool head-to-head benchmark

One headless run per tool on 2026-12-06, same machine, direct exit, Chrome for Testing 158.0.8127.107. The harness is `benchmarks/compare/`; raw data is [benchmarks/compare/results/2026-12-06-headtohead.json](../benchmarks/compare/results/2026-12-06-headtohead.json). IPs are redacted.

## Method

Each arm runs in its own virtual environment and visits three pages: a local enterprise scenario (14 checks), CreepJS and the rebrowser bot detector. Playwright, Patchright and nodriver are pointed at the same Chrome binary with the same window, screen and Vulkan flags. Patchright uses its documented persistent-context mode. Camoufox is a Firefox build and cannot share the Chrome binary or the Chromium-shaped checks; it runs with its own defaults, Linux OS and en-US locale.

| Tool | Version |
|---|---|
| Playwright | 1.65.3 |
| Patchright | 1.64.4 |
| nodriver | 0.50.99 |
| Camoufox | 0.5.9 |
| Zealium | 1.3.3 |

## Results

| Tool | Scenario | Failed scenario checks | CreepJS like / headless / stealth | Rebrowser green / red / yellow / n/a |
|---|---|---|---|---|
| Zealium | 12/14 | pointer, taskbar | 44 / 0 / 0 | 16 / 2 / 1 / 1 |
| Playwright | 9/14 | webdriver, headless_ua, webgl_renderer, webrtc_candidates, taskbar | 50 / 100 / 0 | 10 / 8 / 1 / 1 |
| Patchright | 10/14 | headless_ua, webgl_renderer, webrtc_candidates, taskbar | 50 / 67 / 0 | 14 / 5 / 0 / 1 |
| nodriver | 10/14 | headless_ua, webrtc_candidates, pointer, taskbar | 44 / 67 / 0 | 16 / 3 / 0 / 1 |
| Camoufox | 11/14 | chrome_object, webrtc_candidates, taskbar | 13 / 0 / 0 | 15 / 1 / 0 / 4 |

Camoufox is Firefox. `chrome_object`, the Chromium client-hint checks and the CDP-specific rebrowser rows are not comparable, so its row is reported separately and not ranked against the Chromium arms.

## What the run shows

- Zealium has the best hard headless result of the Chromium arms: 0 percent headless on CreepJS, against 100 for Playwright and 67 for Patchright and nodriver. It also keeps the real GPU renderer and sixteen rebrowser rows green.
- Vanilla Playwright is the weakest arm on every detector: `runtimeEnableLeak`, `navigatorWebdriver`, `ipcFloodingProtection` and `storagePartitioning` are red, and CreepJS reports 100 percent headless.
- Patchright fixes the runtime-enable and webdriver leaks but still reports a headless user agent and falls back to SwiftShader under this launch. It is ahead of Playwright, behind Zealium and nodriver on this suite.
- nodriver is the closest Chromium competitor: sixteen rebrowser rows green, the same 44 percent like-headless as Zealium, and the real GPU. It loses on the headless user agent, the pointer check and WebRTC candidates.
- Camoufox has the lowest like-headless score, 13 percent, but it is a different browser family and its rebrowser n/a rows reflect Chromium-only tests.

## What the numbers do not say

- This is one block, not ten. No confidence intervals, no repeatability claim, and page content can drift between runs.
- The exit is direct and residential-looking only by accident. No proxy, no reputation control, no server-side visibility.
- Equalization is imperfect: Playwright and Patchright still used SwiftShader despite the Vulkan flags; viewport handling differs; Camoufox cannot match the Chromium checks.
- A higher static score does not predict a vendor pass. The fixture is Chrome-shaped and partially encodes Zealium's own policy, especially WebRTC-off.

## Next

The one red shared by every Chromium arm, `mainWorldExecution`, is the target of P1: isolated-world execution for automation. A rerun after P1 should move Zealium and nodriver together, and separate them from Playwright.
