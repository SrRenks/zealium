# Fingerprint coherence corpus

The corpus records canvas, WebGL, fonts, text metrics, audio, codecs, screen and identity signals on a loopback page, then cross-checks them. It never injects or rewrites a value; a contradiction is reported.

Run it with `zealium.diagnostics.coherence.run_coherence(page)`.

## Checks

`canvas_stable`, `webgl_hardware`, `fonts_present`, `text_metrics`, `audio_present`, `codec_support`, `taskbar`, `language_consistency`, `timezone`, `locale`, `dpr`, `hardware_concurrency`.

## Result on this machine

Headless Chrome for Testing 158, 1.3.3-line engine, one run: 11 of 12 checks pass.

- Canvas hashes match across two paints.
- WebGL reports the real AMD RADV renderer, not SwiftShader.
- Three fonts are detected and text metrics differ across families.
- Offline audio renders, and H.264, VP9, AV1 and Opus are all reported as playable.
- Language, timezone, locale, DPR and hardware concurrency are coherent.
- The only failure is `taskbar`: `availHeight` equals `screen.height`. That is the known headless property, recorded here rather than patched.

## Limits

- The corpus measures one machine and one browser build. It does not compare against a population or a vendor.
- Font detection is heuristic: a present family is one whose measurement differs from the serif fallback.
- Audio and codec results can change with build flags and codec licensing.
- A passing corpus means the browser is internally consistent, not that a detector will accept it.
