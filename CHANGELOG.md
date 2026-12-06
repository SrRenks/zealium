# Changelog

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
