# Limitations

These are measured limits, not disclaimers.

## Platform

- Linux x86_64 only in 1.0. The launcher refuses other platforms unless `ZEALIUM_ALLOW_UNSUPPORTED_OS=1`, and no other platform is tested.
- Chrome stable only. Edge on Linux is untested.
- X11 input needs a real display. The Wayland backend goes through ydotool and needs `WAYLAND_DISPLAY`, the binary and its daemon; it is refused otherwise and was not verified on this machine. Windows and macOS input are not implemented.

## Identity

- The engine runs stock Chrome and injects nothing. It cannot claim a different operating system or GPU than the host.
- The strict tier is one real identity per host. Profiles on one host share the same platform, GPU and fonts; the engine labels that honestly instead of pretending otherwise.
- Proxy relays are tested against local fake upstreams. No residential proxy was used in this run, so strict-tier behaviour behind a real exit is unverified.
- Timezone and locale overrides apply only when they differ from the host.
- WebRTC gathering is disabled by launch policy: `RTCPeerConnection` exists but no ICE candidates are produced. Sites that require media calls will not work; this is the stealth tradeoff recorded in D-S11-3.

## Tasks

- Checkpoints store the URL, step index and extracted values. Cookies and storage are not restored on resume.
- Challenge detection raises by policy. Wait and handoff policies are not implemented.
- The scheduler has no rate limiting, proxy health checks or fleet orchestration.
- Workers and service workers are not injected; see [decisions/D-S8-1.md](decisions/D-S8-1.md). A ClientHello capture harness returns JA3 and JA4 in `zealium.network.tls`; the doctor does not report TLS and no per-version HTTP/2 baseline is kept; see [decisions/D-S11-1.md](decisions/D-S11-1.md) and [network.md](network.md).
- Locators resolve against visible controls; a text locator does not see bare text inside an unlisted element.

## Claims

- The doctor compares the engine with stock Chrome on the same host. It is a signal check, not a guarantee about any specific anti-bot vendor.
- The benchmark is indicative: it runs on one machine, without residential exits, and does not include competitor tools yet.
- No claim of being undetectable is made anywhere.

## Measured signals (2026-12-06)

- CreepJS on 1.3.3 reports 0 percent headless, 0 percent stealth and 44 percent like-headless. The remainder is API absences that a real desktop Linux Chrome also shows, plus the missing taskbar.
- Rebrowser reports fifteen checks green, `mainWorldExecution` red and `useragent` red on Chrome for Testing. The first is the main-world execution model; the second is the binary's brand and is not spoofed.
- Headless has no pointing device, so `(any-pointer: none)` matches. A headful session with a real display is the remedy.
- Client Hints brands report Chromium without Google Chrome on this binary. A stable Google Chrome install differs.
