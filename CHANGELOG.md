# Changelog

## 1.5.3 (2026-12-08)

- Input: every pointer and key event sent by `HumanInput` carries a CDP TimeSinceEpoch timestamp, including moves, presses, releases, wheel, drag and shifted keys.
- Network: the Chrome 158 HTTP/2 SETTINGS baseline is recorded, with `baseline_for` and `compare_settings` helpers. The live capture test compares observed pairs with the baseline when the detected Chrome major is known.
- No API changes.

## 1.5.2 (2026-12-08)

- Frames: a detached iframe target is removed from the frame registry, so `Page.frames()` no longer lists a frame that has gone.
- Network: a Chrome test captures a live HTTP/2 preface and SETTINGS through a loopback TLS listener and parses the pairs. The capture uses test-only certificate flags and does not change the engine launch surface.

## 1.5.1 (2026-12-08)

- CDP: the prefix allowlist becomes an exact command set with a golden test. Browser-level methods reject a session id and child-domain methods require one. A Chrome audit trace asserts no forbidden method appears in a normal run.
- Page helpers: `title`, `url`, `content`, `storage_state` and `restore_storage` run in the isolated world; `page.evaluate` stays the documented main-world escape hatch.
- Frames: `Page.frames()` walks the target chain and lists nested OOPIFs. `Frame.goto` and `Frame.set_input_files` work for local and cross-site frames; tests cover an OOPIF upload, frame navigation and a nested cross-site frame.
- Behaviour: `type_text` can inject a wrong character, backspace and correction. `fill_form` fills CSS fields in order, checks focus and clicks submit.
- Network: the HTTP/2 preface and SETTINGS frame parser, a Chrome test that loads a `.test` host through the relay to prove remote DNS, and a refusal of `debug_port` at launch.
- Post-1.5.0 hardening: `ProxyRelay.check()`, a request-header canary, tab focus and drag gestures, and a portable external-binary check on Windows.

## 1.5.0 (2026-12-07)

- Benchmark truth repair: Playwright and Patchright arms now receive their GPU and screen flags. The earlier SwiftShader result was a harness bug and is withdrawn. The harness records the renderer, full check details and a `gpu_ok` flag, and the corrected five-tool run is committed.
- Profile lifecycle: `Browser.close` sends CDP `Browser.close` and waits for exit before the process fallback, so cookies flush. `meta.json` records close type, and `zealium profiles health NAME --json` reports cookie counts, limits, lock, integrity and close state as codes.
- Frame lifecycle: frame-scoped evaluation recovers from a lost execution context, iframe sessions receive user agent and identity overrides, top pages are patched once, and JavaScript dialogs are dismissed on any session.
- CDP audit: `Runtime.addBinding`, `Runtime.compileScript`, `Runtime.getProperties`, `Fetch.enable` and `Network.setExtraHTTPHeaders` are denied. `ZEALIUM_CDP_AUDIT_FILE` records method names, sessions and parameter keys without values. A Linux test inspects the launch line for banned automation flags.
- Display and renderer: headless launches request a 1366x768 screen with a 40 px work area and DPR 1, so the taskbar check passes without scripting. `Capabilities.renderer_class` reports `hardware-vulkan`, `hardware-gl` or `software`.
- Frame graph: first-level OOPIF targets are registered by frame id and appear in `Page.frames()`. `Frame` resolves role, text and CSS locators, snapshots and human input, with click coordinates translated to the top page. Iframe sessions auto-attach for nested frames.
- Coherence corpus: 15 checks, adding font metric vectors, audio configuration and a cross-world consistency check. A synthetic main-world patch is caught by a negative-control test. Taskbar now passes through the work-area display.
- Network: the ClientHello parser reports JA4 alongside JA3. `probe_exit` compares Cloudflare trace and ipinfo from inside the page and fails closed. Network documentation records the HTTP/2 shape and the HTTP/3 gap through the CONNECT relay.
- Behaviour: key hold and flight use bounded log-normal distributions, clicks pause on the target before pressing, and a seeded Kolmogorov-Smirnov test separates the model from a uniform control.
- Benchmark pilot: a three-block, five-tool run with percentile bootstrap intervals and paired differences. Every block produced identical values, so the intervals are zero-width; the report says that means no observed variance, not precision.
- Warm-up: `WarmupPlan` and `run_warmup` visit explicit HTTP(S) pages, dwell and scroll through the human controller, and report real elapsed time plus per-site storage counts. Nothing is backdated or imported.
- External binaries: `zealium browser check --executable PATH` inspects a user-supplied Chrome-like binary without launching it. The engine still does not build or patch Chromium.
- CI: pull requests run Linux unit tests, the Chrome suite and an Xvfb headful job; the full macOS and Windows matrix still runs on every push to `main`.

## 1.4.0 (2026-12-06)

- Automation now runs in an isolated world: locators, snapshots and task actions cannot be seen from the page's main world. `page.evaluate` and task `eval` steps stay main-world.
- Client Hints brands follow the binary: stable Google Chrome presents Google Chrome, Chrome for Testing and Chromium stay unbranded.
- Behaviour: scroll is split into weighted wheel phases, typing ends with a field pause, and `HumanInput.read()` adds a reading dwell.
- New fingerprint coherence corpus over canvas, WebGL, fonts, text metrics, audio, codecs, screen and identity.
- API breadth: `Page.frames()`, frame-scoped isolated evaluation, and `Locator.set_input_files`.
- A five-tool head-to-head benchmark harness and report compare Playwright, Patchright, nodriver, Camoufox and Zealium.

## 1.3.3 (2026-12-06)

- Client Hints `fullVersionList` is populated again on every headless launch, so detectors can read the browser version.
- The headless window is 1360x740 on a 1366x768 screen, so it no longer matches the screen exactly. CreepJS like-headless rating drops from 50 to 44 percent.
- A rebrowser interaction harness and report record which public detector checks pass, fail or cannot run.

## 1.3.2 (2026-12-06)

- Headless user-agent handling moved to the browser-wide `--user-agent` flag, derived from the browser binary's own version. Service workers now report the same agent as pages and dedicated workers instead of `HeadlessChrome`.
- The page-level override remains as a fallback when the version probe fails.

## 1.3.1 (2026-12-06)

- Headless pages override the user agent to the browser's own string with `HeadlessChrome` replaced by `Chrome`, carrying `userAgentMetadata` so Client Hints brands stay populated.
- Headless launches enable Vulkan ANGLE when `/dev/dri` exists, so GPU-capable machines report the real renderer instead of SwiftShader. Machines without a DRM device keep the software renderer.
- The doctor accepts a hidden headless user agent in headless mode and still rejects a headless hint in headful mode.

## 1.3.0 (2026-12-05)

- Enterprise scenario tooling: a public target matrix with attribute-based vendor markers, redacted JSON, hashed screenshots and a published indicative report.
- Local enterprise scenario checker with twelve checks over webdriver, automation globals, headless UA, WebGL, plugins, language consistency, timezone, locale, DPR and ICE candidates.
- Headless launches request a 1366x768 window and screen instead of the 800x600 default, removing the letterboxed screen and viewport mismatch.
- Locator scoring from 1.2.2 remains.

## 1.2.2 (2026-12-05)

- `Page.find(role=?, text=?, css=?)` resolves the best locator, ranks role above text and css, and returns a `Match` with the winning strategy and score.
- Public enterprise scenario matrix (`benchmarks/enterprise.py`) with attribute-based vendor markers, IP redaction, hashed screenshots and an indicative report.
- Local enterprise scenario checker (`zealium.diagnostics.enterprise`) covering webdriver, automation globals, headless UA, WebGL, plugins, language consistency, timezone, locale and ICE candidates.

## 1.2.1 (2026-12-05)

- WebRTC candidate exposure fixed: the launch now uses `--webrtc-ip-handling-policy=disable_non_proxied_udp`, which suppresses host and server-reflexive candidates; the previous force switch did not. Media calls will not connect, which is recorded as the tradeoff in D-S11-3.
- Real-browser test asserts zero ICE candidates and a working `RTCPeerConnection` constructor.

## 1.2.0 (2026-12-05)

- Worker injection runtime: pages auto-attach child targets, and registered patches are injected into dedicated worker sessions through `Runtime.evaluate`. No stealth patch ships.
- Per-domain rate limiting in the scheduler with a token bucket, plus job and per-host statistics.
- TLS ClientHello capture on loopback with a JA3 parser, covered by a generated handshake and a real Chrome run.
- `Page.screenshot`, and a public detector survey with redacted JSON and an indicative report.
- Decision records D-S11-1 and D-S11-2.

## 1.1.0 (2026-12-05)

- Task checkpoints now carry cookies, localStorage and sessionStorage; resume restores them into a fresh profile.
- Non-ASCII input goes through `Input.insertText`, with the missing key events documented.
- Downloads land in a configured directory, and the wait ignores files that existed before the download.
- `Locator.or_` falls back to a second query when the first matches nothing.
- The Wayland input backend goes through ydotool and is refused at open unless the environment supports it.
- Worker injection and automated TLS/JA3 verification are deferred with decision records D-S8-1 and D-S8-2.
- Documentation: API reference, migration guide, limitations, benchmark method and stage reports through S8.

## 1.0.0 (2026-12-05)

- First stable release: Linux-first Chrome engine over the DevTools pipe.
- Identity probe and resolution with contradiction checks, proxy relay, document-start injection runtime, doctor, human input, locators, tasks, guardrails, scheduler, legacy shim, installer and extension protocols.
