# Fingerprint coherence corpus

The corpus records canvas, WebGL, fonts, text metrics, audio, codecs, screen and identity signals on a loopback page, then cross-checks them. It also runs a smaller probe in the page main world and compares the two realms. It never injects or rewrites a value; a contradiction is reported.

Run it with `zealium.diagnostics.coherence.run_coherence(page)`.

## Checks

`canvas_stable`, `webgl_hardware`, `fonts_present`, `text_metrics`, `fonts_distinct`, `audio_present`, `audio_config`, `codec_support`, `taskbar`, `language_consistency`, `timezone`, `locale`, `dpr`, `hardware_concurrency`, `world_consistency`.

## Result on this machine

Headless Chrome for Testing 158, 1.5 development line, one run: **15 of 15 checks pass**.

- Canvas hashes match across two paints.
- WebGL reports the real AMD RADV renderer, not SwiftShader.
- Three fonts are detected, with two distinct metric vectors.
- Offline audio reports 44.1 kHz, one channel, and a stable buffer hash.
- H.264, VP9, AV1 and Opus are all reported as playable.
- The display has a work area: 1366x768 screen, 1366x728 available, so `taskbar` passes without a script override.
- Language, timezone, locale, DPR and hardware concurrency are coherent.
- The isolated and main worlds agree on user agent, webdriver, renderer, timezone, DPR, screen, hardware concurrency and an untouched marker.

The previous 11 of 12 result is superseded: `taskbar` now passes through a real work-area configuration, and the corpus gained audio configuration, font-vector and cross-world checks.

## Negative control

A synthetic main-world patch that sets `window.__zealiumTamper` is detected: the main-world probe sees it, the isolated world does not, and `world_consistency` fails. The test lives in `tests/chrome/test_tamper_control.py`. This proves the audit can catch a patched realm, not just pass a clean one.

## Limits

- The corpus measures one machine and one browser build. It does not compare against a population or a vendor.
- Font detection is heuristic: a present family is one whose measurement differs from the serif fallback.
- Audio and codec results can change with build flags, devices and codec licensing.
- The corpus compares two realms in one browser; it does not prove that a detector sees the same values.
- A passing corpus means the browser is internally consistent, not that a detector will accept it.
