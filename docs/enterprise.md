# Enterprise scenario matrix

Plan and target inventory for the enterprise bot-detection scenarios. The harness is `benchmarks/enterprise.py`; results land in `benchmarks/enterprise/`. This document describes what is tested and what the results can and cannot mean.

## Rules

- Public, account-free pages only. No customer sites, no accounts, no purchases.
- Captchas are recorded, never solved. The harness stops at the challenge and reports it.
- One machine, one exit, headless Chrome for Testing. Results are indicative.
- IP addresses are redacted. Screenshots are hashed and not published.
- Markers come from element attributes, not prose, so a sentence mentioning a vendor does not count as that vendor.

## Target matrix

| ID | URL | What it tests | Confidence |
|---|---|---|---|
| creepjs | https://abrahamjuliot.github.io/creepjs/ | Fingerprint, headless signals, WebRTC candidates, timezone and locale coherence | verified |
| rebrowser | https://bot-detector.rebrowser.net/ | CDP runtime leaks, webdriver flag, viewport | verified |
| browserscan | https://www.browserscan.net/bot-detection | WebDriver, CDP, navigator tampering, headless | verified |
| pixelscan | https://pixelscan.net/bot-check | Headless traces, navigator consistency, IP and WebRTC checks | verified |
| fingerprintjs-oss | https://fingerprintjs.github.io/fingerprintjs/ | Visitor identifier from the open-source library | verified |
| fingerprintjs-demo | https://demo.fingerprint.com/playground | Commercial fingerprint and bot signals playground | verified |
| recaptcha-v3 | https://recaptcha-demo.appspot.com/recaptcha-v3-request-scores.php | reCAPTCHA v3 token and score | verified |
| recaptcha-v2 | https://www.google.com/recaptcha/api2/demo | reCAPTCHA v2 widget presence | verified |
| hcaptcha | https://accounts.hcaptcha.com/demo | hCaptcha widget with the published always-pass test key | verified |
| turnstile | https://demo.turnstile.workers.dev/ | Cloudflare Turnstile widget with documented dummy keys | verified |
| arkose | https://demo.arkoselabs.com/ | Arkose Labs FunCaptcha demo tenant | verified |
| browserleaks-tls | https://browserleaks.com/tls | TLS capabilities and JA3/JA4 display | verified |

## Excluded, with reasons

- Cloudflare Managed Challenge: no official standalone demo. `cloudflarechallenge.com` is Cloudflare Research's WebAuthn attestation experiment, not Managed Challenge.
- DataDome: `bot-tester` evaluates the operator's own domain and the vendor site refuses non-JS clients. No public passive demo.
- Akamai Bot Manager: sales walkthrough only; sensor cookies appear on protected customer domains.
- Kasada: the `becorbot` page returns 401 as of this survey.
- HUMAN/PerimeterX: no public demo; the challenge renders on customer sites.

Testing these would need a first-party zone or written approval, which is the S12 human gate.

## Method

The harness opens each page headless, waits four seconds after load, records title, vendor markers, iframe sources without query strings, visible text and an outcome, hashes a screenshot and discards the pixels. It writes one JSON per run and never submits a captcha.

## Limits

- A marker is evidence that a widget or script is present, not a verdict about the visitor. Server-side decisions are not observable.
- One headless attempt per page says nothing about pass rates, headful tiers or residential exits.
- The pages may change or disappear; the run records dates and errors.
- The TLS column on browserleaks is the site's own report of the browser's capabilities, not a target-path capture.

## Sources

- Cloudflare Turnstile testing keys: https://developers.cloudflare.com/turnstile/troubleshooting/testing/
- Cloudflare Turnstile demo workers: https://github.com/cloudflare/turnstile-demo-workers
- reCAPTCHA demo: https://www.google.com/recaptcha/api2/demo
- hCaptcha docs and test keys: https://docs.hcaptcha.com/
- Arkose demo tenant: https://demo.arkoselabs.com/
- BrowserScan bot detection: https://www.browserscan.net/bot-detection
- Pixelscan bot check: https://pixelscan.net/bot-check
- FingerprintJS open-source demo: https://fingerprintjs.github.io/fingerprintjs/
- Browserleaks TLS: https://browserleaks.com/tls
