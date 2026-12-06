# Rebrowser detector results

One run on 2026-12-06, headless Chrome for Testing 158 on this machine, direct exit. The public page at https://bot-detector.rebrowser.net/ asks the visitor to call several functions; the harness does exactly that and records the table before and after. No captcha is involved.

Raw data: [benchmarks/rebrowser/2026-12-06.json](../benchmarks/rebrowser/2026-12-06.json).

## Green

Fifteen checks pass: `dummyFn`, `sourceUrlLeak`, `runtimeEnableLeak`, `navigatorWebdriver`, `viewport`, `pwInitScripts`, `platformMismatch`, `mobileEmulation`, `documentInterception`, `popupBlocking`, `ipcFloodingProtection`, `cdpBindingGlobals`, `workerConsistency`, `nativeTampering`, `bypassCsp`, `storagePartitioning`.

The important ones for this engine: no runtime-enable leak, no webdriver flag, native functions untouched, and the user agent, platform and client hints agree.

## Red

- `mainWorldExecution`: the page detects that `document.getElementsByClassName` was called from the main world. That is what the engine does; task `eval` and locator scripts run in the page's main world. Fixing it needs isolated-world execution for automation scripts, which is an architectural change with an API cost. Recorded as a known tradeoff.
- `useragent`: `navigator.userAgentData` does not present a Google Chrome brand. The binary is Chrome for Testing, and the harness does not spoof the brand. A stable Google Chrome install would present a different result.

## Yellow

- `headless`: `(any-pointer: none)` matches on a desktop user agent. The browser has no pointing device in headless mode. This is a real signal, not a bug in the harness.

## Not applicable

- `exposeFunctionLeak` needs `page.exposeFunction`, which this engine does not offer by design, so the test has nothing to trigger.

## Limits

One machine, one exit, one run, headless. The page is third-party and can change. The triggers are the calls the page itself advertises; nothing is bypassed.
