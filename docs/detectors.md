# Public detector survey

Date: 2026-12-06, one run. Machine: Linux 7.3.6, Chrome for Testing 158, headless tier, no residential proxy. The raw result is in [benchmarks/detectors/2026-12-06.json](../../benchmarks/detectors/2026-12-06.json); IP addresses are redacted. Screenshots were captured locally and are withheld because they contain the machine's public address.

This is indicative, not a vendor score. One machine, one exit, one run, and the headless tier is the known-weak configuration.

## Results

| Page | What the page reported |
|---|---|
| CreepJS | Fingerprint and fuzzy IDs produced. Headless signals flagged. WebRTC host and server-reflexive candidates present. Timezone `America/Sao_Paulo`, locale `en-US`. |
| Rebrowser detector | `runtimeEnableLeak` green, "No leak detected". `navigatorWebdriver` green. `viewport` green, different from automation defaults. Tests that need an interaction trigger stayed grey. |
| Browserleaks JavaScript | JavaScript and inline scripts enabled. Screen 800×600 with letterboxing, viewport 765×437. System time GMT-0300, Brasilia Standard Time. Intl locale `en-US`. |
| Browserleaks WebRTC | Public address visible, local address hidden, page reports "No Leak". `RTCPeerConnection` available. |

## What this says

- The control plane is quiet: the rebrowser page found no runtime-enable leak and no webdriver flag. That matches the engine design.
- The headless tier is visible. CreepJS marks headless signals, and the default headless screen and viewport sizes are themselves unusual. Headful is the claimable tier; headless is a CI and server convenience with known limits.
- ICE candidates appeared in CreepJS with host and server-reflexive entries. The launch at survey time used `--force-webrtc-ip-handling-policy`, which the follow-up showed to be ineffective: the effective switch is `--webrtc-ip-handling-policy`. See [decisions/D-S11-3.md](decisions/D-S11-3.md); the engine now gathers zero candidates in the local test.
- Browserleaks reports no local-IP leak and shows the public address, which is what an unproxied browser does.

## Limits

- Public detector pages only; no accounts and no customer sites.
- No residential exit, so IP reputation and proxy coherence were not exercised.
- One run per page, no statistical spread.
- The pages are third-party and can change without notice.
