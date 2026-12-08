# Network verification

## TLS fingerprints

`zealium.network.tls.parse_client_hello` returns both `ja3` and `ja4`. The engine captures a real ClientHello from Chrome through a loopback listener; it never synthesizes one.

Use JA4 as the comparison value. In a measured Chrome for Testing 158 run, three fresh profiles produced three different JA3 hashes but the same JA4: `t13d1518h2_8daaf6152771_4980c97edce0`. JA3 is sensitive to extension order and GREASE; JA4 sorts the inputs. A test that asserts JA3 stability would chase noise.

The engine does not spoof TLS. The value being judged is the real Chrome stack behind a CONNECT proxy; MITM or patched BoringSSL would replace it and is out of scope.

## HTTP/2 and HTTP/3

Through the TCP CONNECT relay, Chrome negotiates HTTP/2 and reports `http=http/2` in the Cloudflare trace. HTTP/3 is not available because the relay has no UDP path. This is a documented tradeoff: an HTTP/3-capable egress needs UDP and is a separate design.

The HTTP/2 SETTINGS shape observed from Chrome 158 is:

```text
1:65536;2:0;4:6291456;6:262144|15663105|0|m,a,s,p
```

`zealium.network.http2.parse_settings` reads the preface and the non-ACK SETTINGS frame and returns the pairs; `format_settings` renders the label. A Chrome test captures a live preface and SETTINGS through a loopback TLS listener using a temporary certificate and the test-only certificate flags; the engine itself never uses those flags. The Chrome 158 baseline is recorded as SETTINGS IDs 1, 2, 4 and 6 with values 65536, 0, 6291456 and 262144. The live capture test compares the observed pairs with the baseline when the detected major has one; unknown versions are parsed but not judged. The doctor still does not report HTTP/2.

## Exit probe

`zealium.network.exit.probe_exit(page)` fetches Cloudflare's trace and ipinfo from inside the page, so the request follows the session's network path. It compares the two answers and fails closed on:

- `trace_missing`, `ipinfo_missing`
- `exit_ip_mismatch`
- `country_mismatch`, `country_missing`
- `timezone_missing`

It is direct-exit only. A proxy exit needs the proxy under test, real credentials and an accepted-risk target; that is asset-gated.

## DNS

With a CONNECT proxy, DNS is remote: Chrome sends the hostname to the proxy and the proxy resolves it. A local resolver is only used for the proxy host itself.

A Chrome test loads `http://dns-proof.zealium.test/` through the relay. The fake upstream receives the `.test` hostname, and the page loads, so the name was not resolved locally. A netlog comparison is still not run.

## Header guard

`debug_port` is refused at launch, so a second control channel cannot be opened. `Network.setExtraHTTPHeaders` is denied at the CDP layer. UA and Client Hints come from `Emulation.setUserAgentOverride` and the binary-aware derivation, not from injected headers. A loopback canary test asserts that a request carries no `X-Zealium`, `Proxy-Connection` or `X-Forwarded-For` header. Header order is not compared to stock Chrome yet.

## Proxy health

`ProxyRelay.check()` performs one CONNECT through the relay and returns `ok`, the upstream status and an error. The unit tests cover a working upstream, a 407 upstream and a relay that cannot reach its upstream. A failed check is a fail-closed signal; the engine never falls back to a direct connection.

## Limits

- No residential or datacenter proxy was used in this run.
- No HTTP/3 path exists.
- The exit probe calls two public services; their availability is not controlled here.
- No vendor visibility is measured.
