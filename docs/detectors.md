# Public detector survey

Date: 2026-12-06, four runs. Machine: Linux 7.3.6, Chrome for Testing 158, headless tier, no residential proxy. The runs are on 1.2.0 ([JSON](../../benchmarks/detectors/2026-12-06-1.2.0.json)), 1.2.1 ([JSON](../../benchmarks/detectors/2026-12-06-1.2.1.json)), 1.3.1 ([JSON](../../benchmarks/detectors/2026-12-06-1.3.1.json)) and 1.3.2 ([JSON](../../benchmarks/detectors/2026-12-06-1.3.2.json)). IP addresses are redacted and screenshots are withheld because they contain the machine's public address.

This is indicative, not a vendor score. One machine, one exit, one run, and the headless tier is the known-weak configuration.

## Results

| Page | What the page reported |
|---|---|
| CreepJS | Fingerprint and fuzzy IDs produced. Headless signals flagged. WebRTC host and server-reflexive candidates present. Timezone `America/Sao_Paulo`, locale `en-US`. |
| Rebrowser detector | `runtimeEnableLeak` green, "No leak detected". `navigatorWebdriver` green. `viewport` green, different from automation defaults. Tests that need an interaction trigger stayed grey. |
| Browserleaks JavaScript | JavaScript and inline scripts enabled. Screen 800×600 with letterboxing, viewport 765×437. System time GMT-0300, Brasilia Standard Time. Intl locale `en-US`. |
| Browserleaks WebRTC | 1.2.0: public address visible, local address hidden, page reports "No Leak". |

## Rerun on 1.2.1

After the WebRTC policy fix, the same pages were visited again:

- CreepJS reports host connection blocked and stun connection blocked, with zero candidate entries in the page text.
- Browserleaks WebRTC shows no local or public address in its WebRTC section.
- The rebrowser page kept its no-leak runtime result, and the headless signals remain visible.

## Rerun on 1.3.1

After the user-agent and renderer changes:

- Browserleaks reports a 1366×768 screen with a 1351×625 viewport instead of the letterboxed 800×600.
- CreepJS drops its headless confidence from 67 percent to 33 percent. It still reports chromium true and flags some headless traits.
- WebRTC stays blocked and the rebrowser result is unchanged.

## Rerun on 1.3.2

After the service-worker user-agent fix:

- CreepJS headless confidence is 0 percent. The "like headless" heuristic still shows 50 percent, `chromium: true` remains, and WebRTC stays blocked.
- Browserleaks keeps the 1366x768 screen and the rebrowser result is unchanged.

## What this says

- The control plane is quiet: the rebrowser page found no runtime-enable leak and no webdriver flag. That matches the engine design.
- The headless tier is visible. CreepJS marks headless signals, and the default headless screen and viewport sizes are themselves unusual. Headful is the claimable tier; headless is a CI and server convenience with known limits.
- ICE candidates appeared in CreepJS on the first run. The follow-up showed the launch used an ineffective switch; `--webrtc-ip-handling-policy` replaced it and the rerun reports blocked WebRTC with zero candidates. See [decisions/D-S11-3.md](decisions/D-S11-3.md).
- Browserleaks reports no local-IP leak and shows the public address, which is what an unproxied browser does.

## Limits

- Public detector pages only; no accounts and no customer sites.
- No residential exit, so IP reputation and proxy coherence were not exercised.
- One run per page, no statistical spread.
- The pages are third-party and can change without notice.
