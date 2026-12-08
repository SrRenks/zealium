# Production readiness and competitive plan

Status: assessment and plan, 2026-12-08. This is not a release note and makes no undetectability claim.

## Verdict

Zealium has a credible stealth core and is not production ready as a platform.

The engine runs stock Chrome over the DevTools pipe, keeps automation out of the main world by default, resolves identity from host facts, and can explain what it sees. Those are real differentiators. What is missing is the layer that turns an engine into a product: contexts and session lifecycle, proxy pools and health, fleet orchestration, observability, security at rest, an agent-facing tool protocol, and evidence against real exits.

Competitors split into three groups:

- Stealth libraries: Patchright, Camoufox, nodriver and plain Playwright. They are close on static detector scores and cheap to adopt.
- Anti-detect suites: Multilogin, GoLogin, AdsPower, Kameleo, Octo and Dolphin. They sell profile isolation, fingerprint templates, proxy bundles, team features and APIs or MCP servers.
- Cloud browser infrastructure: Browserbase, Steel and Browserless. They sell managed sessions, stealth, proxies, recordings and scale.

Zealium can compete on transparency, real-Chrome fidelity on Linux, auditability and agent-native control. It cannot compete on managed infrastructure, OS and GPU diversity, or team workflows without building or buying that layer.

## Scorecard

Scores are 0 to 5. Production needs at least 4 in every row.

| Area | Score | Why |
|---|---:|---|
| Stealth core, Linux Chrome | 4 | Real Chrome, pipe transport, exact CDP inventory, isolated worlds, coherence checks, AX and HAR, no spoofing |
| Network and proxy platform | 2 | One proxy per identity, relay and health check exist; no pool, rotation, sticky sessions or real-exit evidence |
| API breadth | 2 | Navigation, locators, frames, tasks, HAR, AX; no contexts, permissions, trace, video, interception or mobile |
| Reliability | 3 | Graceful close, profile health, dialogs, frame recovery; no retry policy, crash recovery, cancellation contract or soak data |
| Scale and fleet | 2 | In-process scheduler with concurrency cap and per-domain token buckets; no worker pool, queue, isolation or fleet control |
| Observability | 2 | HAR, audit tap, doctor; no metrics, tracing, structured run log, dashboard or artifact store |
| Security | 2 | Local profiles, token kept out of argv; no encryption at rest, service auth, sandbox policy or external audit |
| Agent experience | 2 | Python API, AX snapshot, tasks and checkpoints; no MCP server, tool schema, AX refs, self-healing or confirmation gates |
| Evidence | 2 | Three-block pilot, public detectors, one host, direct exit; no real proxy or vendor pass rates |
| Docs and support | 2 | Good API and decision docs; stale limitations, no deployment guide, SLA, support or version policy |

## What already exists

- Chrome over `--remote-debugging-pipe`, no debugging port, exact command inventory, no `Runtime.enable`, `Console.enable` or `Debugger.*`.
- Identity coherence from host facts, binary-aware Client Hints, timezone and locale overrides, doctor and coherence corpus.
- Isolated-world automation, locators, snapshots, nested OOPIF frames, frame uploads and navigation, dialog dismissal.
- Profile persistence, graceful close, `meta.json`, `ProfileHealth`, warm-up plans.
- Proxy relay with authentication, health check, fail-closed policy, fake-upstream tests, JA3/JA4 parsing and a Chrome 158 HTTP/2 baseline.
- Scheduler with a concurrency cap, profile serialization and per-domain token buckets. The API docs do not describe it yet.
- Minimal HAR recorder, accessibility-tree snapshot, audit tap, external-browser inspection.
- CI: Linux pull requests, full Ubuntu, Windows and macOS matrix on main, Chrome and Xvfb headful jobs.
- Releases 1.5.0 to 1.5.3 on PyPI and GitHub.

## Gap matrix

Severity: P0 blocks production, P1 blocks credible competition, P2 parity and polish.

| Gap | Severity | Current state | Needed | Autonomous? |
|---|---|---|---|---|
| Browser contexts and tabs | P0 | One default context per browser; pages exist | Create and dispose contexts, scoped storage, permissions and downloads, tab lifecycle | Yes |
| Permission and geolocation contract | P0 | No permission API | Grant, reset and audit permissions; coherent geolocation with timezone and exit | Yes |
| Proxy pools and rotation | P0 | One `ProxySpec` per identity | Pool, sticky sessions, rotation policy, health, geo and ASN matching, fail closed, metrics | Code yes; real exits no |
| Retry, cancellation and crash recovery | P0 | Some retries in frames and dialogs; no public contract | Typed retry policy, idempotency, cancellation, orphan cleanup, restart recovery | Yes |
| Task resume without storage | P0 | Checkpoints store URL, step and values only | Persist cookies and storage through graceful close; restore on resume with limits | Yes |
| Fleet and deployment | P0 | In-process scheduler | Worker service, queue, resource limits, graceful drain, Docker and Kubernetes manifests, health endpoints | Yes |
| Observability | P0 | HAR and doctor only | Structured logs, per-run IDs, Prometheus metrics, OpenTelemetry traces, artifact store, run dashboard | Yes |
| Security at rest and auth | P0 | Local profile directories; proxy password in memory | Encrypt profiles and cookies, secret handling, API auth, audit log, sandbox policy | Yes |
| Agent protocol | P1 | Python API only | MCP server and JSON tool schema; AX-ref actions; screenshots; budgets; confirmation gates; typed errors | Yes |
| Self-healing actions | P1 | Locator resolution and `find` ranking | Fallback chain across AX, role, text and CSS; retry with backoff; page-state diff; plan repair | Yes |
| Proxy exit evidence | P1 | Direct exit only | Real residential and datacenter exits, ASN and timezone checks, before and after measurements | No, needs proxies |
| Vendor and challenge evidence | P1 | Public detectors, no vendor accounts | Frozen vendor lab, challenge pass rates, page hashes, drift monitoring | Partly; public pages only |
| Benchmark rigor | P1 | Three blocks, identical results | N at least 30, randomized order, page hashes, paired statistics, freshness checks | Yes |
| Trace, video and codegen | P2 | Not implemented | Decide whether to add; each adds surface and detection risk | Yes |
| Fetch interception | P2 | Denied by design | Add only with a strict opt-in tier and clear detection tradeoff | Yes |
| Mobile emulation | P2 | None | Reject strict mode; optional viewport and touch mode with documented incoherence | Yes |
| Windows and macOS | P2 | Linux only | Real hosts or devices, not emulation | No, needs hardware |
| GPU and font diversity | P2 | One host shares GPU and fonts | Real heterogeneous hosts | No, needs hardware |
| Docs and support | P1 | Stale limitations, no production guide | Deployment, operations, security, SLA, support and version policy | Yes |

## Competitive comparison

| Capability | Zealium | Patchright | Camoufox | Anti-detect suites | Cloud browser infra |
|---|---|---|---|---|---|
| Real Chrome | Yes, stock | Patched Playwright | Patched Firefox | Bundled Chromium and Firefox variants | Often Chromium builds |
| Main-world automation leak | Isolated by default | Main-world red in rebrowser | Isolated Juggler copy | Varies | Varies |
| Fingerprint control | Coherence only, no spoofing | Driver patches | Generated Firefox fingerprints | Extensive spoofing templates | Stealth presets |
| OS and GPU diversity | One Linux host | Host OS | Host OS | Bundled profiles and templates | Managed fleet |
| Proxy platform | Single relay, no pool | Bring your own | GeoIP and proxies | Bundled proxy marketplaces | Bundled proxies |
| Agent API | Python, AX, HAR; no MCP | Playwright API | Python API | APIs and MCP in several suites | SDKs, session APIs |
| Scale and fleet | In-process scheduler | Process at a time | Process at a time | Profile managers | Managed concurrency |
| Observability | HAR, doctor | Playwright traces | Limited | Team dashboards | Recordings, Live View |
| Security and compliance | No service auth or encryption | Library scope | Library scope | SOC 2 claims in some suites | Vendor controls |
| Price | Open source | Open source | Open source | Per profile | Per minute and bandwidth |

Sources for the competitor shape: Camoufox describes isolated page agents and inconsistent fingerprints as an ongoing maintenance problem ([Camoufox stealth](https://camoufox.com/stealth/)). Cloudflare documents JA3 and JA4 as TLS fingerprints and sells JA4 signals to Enterprise Bot Management customers ([Cloudflare JA3/JA4](https://developers.cloudflare.com/bots/additional-configurations/ja3-ja4-fingerprint/)). Anti-detect suites advertise profile APIs and MCP integration ([GoLogin MCP](https://gologin.mintlify.dev/docs/api-reference/ai-integrations/mcp-server), [AdsPower MCP](https://www.adspower.net/blog/adspower-mcp-server-review-automation), [Octo API](https://octobrowser.app/blogs/browser-automation-professional-profiles/), [Kameleo 5.0](https://kameleo.io/blog/kameleo-5-0-less-setup-more-scraping)). Cloud browser infrastructure sells managed sessions, stealth, recording and proxies ([Browserbase vs Steel](https://www.respan.ai/market-map/compare/browserbase-vs-steel)). Agent frameworks expose AX snapshots or MCP tools and show that reliability on complex tasks is still uneven ([Playwright MCP](https://www.npmjs.com/package/@playwright/mcp/v/0.0.66-alpha-2026-02-12), [Stagehand](https://pypi.org/project/stagehand/3.19.5/), [Browser Use integrations](https://docs.browser-use.com/open-source/integrations)).

A recent agent-stealth benchmark reports that browser and behavioural modifications are complementary, and that either alone remains detectable on its suite. It also notes that detector acceptance does not prove behavioural resemblance ([Are Web Agents Still Detectable?](https://arxiv.org/abs/2611.31962)). That supports the current no-spoofing, coherence-plus-behaviour direction, and it argues against claiming a vendor pass from static checks.

## The autonomy boundary

What an AI agent can do here on its own:

- Implement and test every software-only item in the matrix.
- Run public detectors, local challenge replicas, load tests, soak tests and browser-version matrices.
- Build a local vendor lab that reproduces published signals: TLS, HTTP/2, header order, CDP leaks, permissions, headless indicators, fingerprint coherence and simple behaviour checks.
- Use Cloudflare Turnstile dummy keys to test integration, not to prove challenge solving. The dummy keys are documented as always-pass test keys ([Cloudflare testing](https://developers.cloudflare.com/turnstile/troubleshooting/testing/)).
- Download Chrome for Testing builds, diff versions, and run the matrix without human involvement.
- Write deployment artifacts, docs, migrations and support material.

What an AI agent cannot do alone:

- Buy residential or datacenter proxies and verify real exit reputation. Proxy detection depends on address history and ASN behaviour that cannot be simulated ([VPN and proxy detection complexity](https://ipasis.com/blog/engineering-complexity-vpn-proxy-detection)).
- Obtain authorized accounts and customer targets, or accept legal and terms-of-service risk.
- Provide real Windows, macOS or GPU diversity. Emulation is detectable and was already rejected.
- Build and maintain a patched Chromium under the current hardware limit.
- Pass enterprise vendor labs that require accounts, contracts or allowlisted test domains.
- Provide an external security audit, SOC 2 report or SLA.

The plan below separates those two lanes. No phase may claim a real-exit or vendor result from a local lab.

## Roadmap

Each phase is a set of small goals with a proof gate. Software-only phases can run autonomously. Asset-gated phases stop for user action.

### R0. Truth and contract, 2 to 3 days

- Reconcile stale docs, including the scheduler rate-limit claim and the HTTP/2 paragraph.
- Publish a production contract: supported platform, lifecycle, error taxonomy, data handling, limits.
- Freeze the benchmark suite and its page hashes.

Proof: docs lint and link check, a limitations page that matches code, no contradictory claims.

### R1. Reliability core, 1 to 2 weeks

- Browser contexts, tabs, permissions and geolocation.
- Retry and cancellation policy, idempotent actions, orphan cleanup, crash recovery.
- Task resume with cookies and storage, using graceful close.
- Profile encryption at rest and secret handling.

Proof: Chrome tests for each lifecycle, forced-crash recovery test, resume test, encryption-at-rest test, 24-hour soak without leaked processes.

### R2. Network platform, 1 to 2 weeks

- Proxy pool with sticky and rotating sessions, health, geo and ASN matching, failover, per-pool metrics.
- Integrate pools with scheduler, profiles and identity resolver; refuse mismatched exits.
- DNS and netlog evidence, HTTP/2 and JA4 checks in doctor where feasible.

Proof: fake-pool unit tests, loopback proxy matrix, fail-closed tests, no direct fallback, scheduler metrics.

### R3. Agent platform, 2 to 3 weeks

- MCP server and JSON tool schema: navigate, snapshot, click, fill, type, scroll, extract, screenshot, wait, run task, read artifacts.
- AX-ref actions and fallback chain across AX, role, text and CSS.
- Budgets, timeouts, confirmation gates for destructive actions, typed errors and recovery hints.
- Multi-tab and context-scoped tools.
- Self-healing: retry, page-state diff, locator repair, plan checkpoint resume.

Proof: deterministic MCP tool tests, a scripted agent loop on a fixture site, recovery tests, no unbounded waits.

### R4. Observability and operations, 1 to 2 weeks

- Structured run logs with IDs, Prometheus metrics, OpenTelemetry traces, artifact store for HAR, AX and screenshots.
- Run dashboard or CLI report; health and readiness endpoints.
- Docker image, Compose and Kubernetes manifests, graceful drain.

Proof: metric assertions, trace propagation test, container smoke test, load test report.

### R5. Scale and fleet, 2 to 3 weeks

- Worker service and queue, profile claiming, resource limits, concurrency per host and per profile.
- Horizontal deployment, rolling restart, no orphaned Chrome, backpressure.
- Cost and efficiency measurement: CPU, RSS, startup p95, sessions per host.

Proof: 100 concurrent sessions on a reference host, 10,000 task soak, zero leaked processes, documented capacity envelope.

### R6. Competitive evidence, 2 to 3 weeks plus assets

- N at least 30 randomized paired blocks, page hashes, drift monitoring, confidence intervals.
- Local vendor lab and public detectors; separate local and real-exit results.
- Real proxy and account validation only after user supplies assets.

Proof: reproducible report with raw JSON, intervals, exclusions and a clear no-claim rule for untested exits.

### R7. Parity features, only after R1 to R5

- Trace, video, codegen, Fetch interception and mobile mode as opt-in tiers with documented tradeoffs.
- Decide each by measured demand, not by checklist parity.

## Production exit criteria

A release can be called production ready only when all of these hold:

- 30-day soak on the reference deployment with 99.5 percent task success and no orphaned Chrome or profile locks.
- 100 concurrent sessions on one reference host, with p95 startup, CPU, RSS and failure rates published.
- Every P0 gap closed with a test, not a document.
- Error taxonomy and retry policy documented and exercised.
- Profiles and secrets encrypted at rest; API or service auth enforced; audit log available.
- Agent MCP surface covered by deterministic tests and one end-to-end scripted loop.
- Benchmark at N at least 30 with randomized order and page hashes.
- Real proxy and vendor claims either measured with assets or explicitly absent.
- Deployment guide, operations runbook, security notes, support policy and version policy published.

## Competitive claim policy

- Static detector scores are directional. They do not prove a vendor pass.
- A result is labelled direct exit, proxy exit, local lab or real vendor. The four are never mixed.
- No result is called undetectable.
- A claim of parity or superiority must name the suite, browser version, exit type, page hash and sample size.
- Efficiency claims require CPU, RSS, startup and concurrency measurements, not impressions.

## Recommended first move

Start with R1 and R3 in parallel where they do not collide: reliability primitives first, then the MCP and AX-ref agent surface. That combination is the clearest differentiator against Patchright and Camoufox, which are libraries without a platform, and against anti-detect suites, which have profiles but weaker transparent Chrome fidelity on Linux.

Do not start R6 or any real-exit claim until the user supplies proxies and authorized targets.

## Sources

- Camoufox stealth overview: https://camoufox.com/stealth/
- Cloudflare JA3/JA4: https://developers.cloudflare.com/bots/additional-configurations/ja3-ja4-fingerprint/
- Cloudflare Turnstile testing keys: https://developers.cloudflare.com/turnstile/troubleshooting/testing/
- Are Web Agents Still Detectable?: https://arxiv.org/abs/2611.31962
- GoLogin MCP: https://gologin.mintlify.dev/docs/api-reference/ai-integrations/mcp-server
- AdsPower MCP: https://www.adspower.net/blog/adspower-mcp-server-review-automation
- Octo API: https://octobrowser.app/blogs/browser-automation-professional-profiles/
- Kameleo 5.0: https://kameleo.io/blog/kameleo-5-0-less-setup-more-scraping
- Browserbase vs Steel: https://www.respan.ai/market-map/compare/browserbase-vs-steel
- Playwright MCP: https://www.npmjs.com/package/@playwright/mcp/v/0.0.66-alpha-2026-02-12
- Stagehand: https://pypi.org/project/stagehand/3.19.5/
- Browser Use integrations: https://docs.browser-use.com/open-source/integrations
- Proxy detection complexity: https://ipasis.com/blog/engineering-complexity-vpn-proxy-detection
