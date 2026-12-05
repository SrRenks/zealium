# Indicative benchmark

This measures the doctor on one host: Chrome for Testing 158, headless tier, three runs. It is a stability and timing check, not a market proof. The raw result is in [benchmarks/results/2026-12-05.json](benchmarks/results/2026-12-05.json).

## Method

- Run `python benchmarks/run.py` with `ZEALIUM_CHROME` set.
- Each run opens a browser, loads the doctor page from loopback, reads eighteen signals, and closes the browser.
- The engine runs stock Chrome and injects nothing, so the doctor is also the stock-Chrome baseline: a score of 100 means the engine added no signal of its own.

## Results

| Run | Tier | Score | Checks | Seconds |
|---|---|---|---|---|
| 1 | headless | 100.0 | 18/18 | 0.45 |
| 2 | headless | 100.0 | 18/18 | 0.40 |
| 3 | headless | 100.0 | 18/18 | 0.41 |

Headful was verified earlier in the S2 stage report at 100.0 with 20 of 20 checks. It is not in this run because the desktop session was locked, and a headful doctor cannot load a page on a locked display.

## What is not measured

- Competitor tools. Comparing patchright, nodriver and Camoufox needs separate environments and a controlled host and exit IP; that is S8 work.
- Residential proxies and real targets. The run had neither.
- Any vendor-specific anti-bot score. The doctor checks signal consistency, not a vendor's verdict.

The honest claim from this run is narrow: on this machine, the engine starts a browser, serves a page, passes every doctor check and adds no artifact, three times out of three, in under half a second per run.
