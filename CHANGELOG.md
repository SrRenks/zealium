# Changelog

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
