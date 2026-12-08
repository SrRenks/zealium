# Artifacts

## HAR

```python
await page.start_har()
await page.goto("https://example.com/")
har = await page.stop_har()
```

`stop_har` returns a HAR 1.2 document with a `log.entries` list. Each entry records the request method, URL, headers and query string, plus the response status, protocol, MIME type and headers, and the wait time between the request and response events.

The recorder listens to CDP `Network.requestWillBeSent` and `Network.responseReceived` for one page session. It starts `Network.enable` and stops `Network.disable`.

## Limits

- No response bodies, request bodies, cookies or WebSocket frames.
- No redirect entries are synthesized; a redirected request may reuse the same request id and the last event wins.
- Sizes are `-1` because they are not measured.
- Resource types, timings other than wait, and server IP addresses are not populated.
- The log covers one page session; iframes with their own targets are not included.
- This is an artifact for debugging and audit, not a performance profile.
