# Stage goals and autonomous workflow

This document defines how Zealium 1.0 is executed as a sequence of stage goals. Each stage has one goal, explicit evidence, and a set of decisions that can change the next goal. Goals are created, closed and recreated by the agent without asking, except at the gates listed below.

## Principles

- One active goal per stage. Parallel subagents work inside a stage, never across stage goals.
- A stage closes on evidence, not on code volume. Tests, CI, real-browser runs and detector output are the evidence.
- Decisions are recorded when they are made, with the alternatives that lost, so a later goal can be recreated from the record instead of from memory.
- A goal that no longer matches the evidence is closed and replaced, not stretched. The replacement cites the decision that changed it.
- The agent may create, pause, resume, close and recreate goals on its own. It may not pass a gate without the human.
- `main` is never pushed to directly; every stage lands through a pull request, and merging is a human gate.

## Stage map

| Stage | Scope | Autonomy | Max rounds | Gate |
|---|---|---|---|---|
| S0 | Bootstrap: package, transport, API, identity core | A | done | none |
| S1 | Identity and network: probe, geo, relay, overrides, headless | A | 8 | CI green |
| S2 | Stealth and doctor: injection, fidelity, patch audit, baseline | B | 12 | doctor not worse than stock Chrome |
| S3 | Human input: motion, keyboard, scroll, X11 only | A | 8 | event-shape evidence |
| S4 | Autonomy: snapshot, locators, actions, tasks, scheduler | B | 12 | 12 flows, 20 runs, resume |
| S5 | Compatibility and plugins: legacy shim, install, protocols | A | 6 | examples run |
| S6 | Verification: docs and RC autonomous, Linux benchmark gated | A for docs, B for benchmark | 8 | RC builds, indicative benchmark |
| S7 | Release 1.0.0 | C | 2 | PyPI token and publish |
| S8 | 1.1 backlog | A | 8 | per item |
| S9 | Patched Chromium 2.0, open source, unsigned | C | 6 | hardware and release decision |

Autonomy levels:

- A: the agent creates, closes and recreates the goal, implements, tests, commits, pushes and continues. Human only reads the report.
- B: same as A, but the stage cannot close until a named metric is met. If the metric is missed after the round budget, the agent re-plans and either continues with a new goal or blocks with evidence.
- C: human gate. The agent prepares everything and stops before the irreversible action.

## Goal lifecycle

1. Preconditions. The previous stage report exists and its exit evidence is passing in CI.
2. Create. The agent creates one goal with the stage objective template, the round budget, and the exclusions.
3. Execute. Each round: read `.ai/session.md`, implement the smallest complete slice, run tests, lint, commit, push, watch CI, fix, record.
4. Review. A fresh-context subagent reviews the diff for bugs, overreach and missing tests. Valid findings are fixed before the stage report.
5. Report. Write `docs/stages/S<N>.md` with what changed, evidence links, decisions and open questions.
6. Close. Mark the goal complete only when the evidence is attached. If the same blocker survives three rounds, mark it blocked with that blocker stated.
7. Recreate. When a decision changes scope, close the current goal and create the next one citing the decision. Never edit a goal objective silently.

Goal objective template:

```
Stage S<N> (<name>): <one sentence scope>.
Evidence required: <measurable list>.
Excluded: <what not to touch>.
Max rounds: <n>.
```

## Decision log

Every decision that can change a later goal is recorded as one entry:

```
D-<stage>-<n>: <decision>
Alternatives: <what lost>
Evidence: <test, benchmark, detector run, issue>
Impact: <which future goal fields change>
Revisit when: <trigger>
```

Working decisions live in `.ai/assumptions.md`. Decisions that change the public product are promoted to `docs/decisions/<id>.md` in the same stage.

## Evidence per stage

- Unit and integration tests, with the command that ran them.
- CI run link for the pushed commit.
- Real-browser run output, including the Chrome major and the headless or headful mode.
- Doctor JSON against the same profile, and against stock Chrome on the same host.
- Benchmark JSON when the stage makes a performance or stealth claim.
- Commit SHAs and the pull request link.

A stage report is one file. It links evidence, it does not paste logs.

## Recreate triggers

- Exit criteria met early or missed after the round budget.
- A decision changes scope, order or the round budget.
- A Chrome stable or security release changes the facts the patches rely on.
- A detector regression on the doctor baseline.
- Three consecutive rounds blocked by the same cause.
- A security issue in a dependency or in the engine.

## Autonomy rules

Allowed without asking, inside an authorized stage:

- Create, pause, resume, close and recreate goals.
- Create branches, commit, push, open and update draft pull requests.
- Install development tools and browser builds under `~/.zealium`.
- Run tests, browsers, probes and detectors against public pages.
- Edit code, tests, fixtures and documentation.
- Write stage reports and decision records.
- Create or rename Zealium repositories under the account.

Requires a human gate:

- Publishing to PyPI or any package registry.
- Merging to `main`.
- Deleting repositories, branches or profile data.
- Any payment, credential, certificate or signing secret.
- Automating third-party customer sites or creating accounts.
- Releasing or publishing the patched Chromium build.
- Changing a stage exit criterion or a gate level.

## Stage definitions

### S1: identity and network

Objective: the engine launches a real browser on Linux, reads the facts a page would see, resolves an identity from those facts and the exit geography, applies only the overrides the identity needs, and refuses contradictions.

Workstreams: host probe, geo resolver, proxy relay with local fake upstreams, per-session overrides, headless tier, real-browser CI.

Exit evidence: headless and headful launch on Linux with Chrome for Testing; CI installs Chrome for Testing on Linux and runs a real-browser smoke test; identity conflict cases raise; relay tunnels through fake HTTP and SOCKS5 upstreams with auth; no listening debug port; pull request CI green.

Decisions that may change later goals: relay auth path, geo source, headless policy, whether OS input is required for strict.

Round budget: 8.

### S2: stealth and doctor

Objective: patches apply at document start on every target, preserve descriptors and function identity, and the doctor proves the profile is no worse than stock Chrome on the same host.

Workstreams: injection runtime, fidelity helpers, patch inventory audit, doctor checks, stock-Chrome baseline.

Exit evidence: doctor score delta of zero or better on the same host; no `Runtime.enable` or `Console.enable` in the trace; canvas, audio and WebGL hashes stable across ten reloads and two restarts; every surviving patch has a failing check behind it.

Decisions: final patch set, whether the patched Chromium spike is justified, detector rework budget.

Round budget: 12.

### S3: human input

Objective: input is action-driven, idle-aware and platform-native where available.

Workstreams: motion model, keyboard model, scroll physics, idle scheduler, X11 backend. Windows and macOS backends move to S8.

Exit evidence: event-shape tests for key, code, text and input order; no background motion when idle; OS input capability reported and refused cleanly when unavailable; comparison of CDP and X11 event sequences.

Decisions: default input backend, Wayland support, whether OS input flips on for the strict tier.

Round budget: 8.

### S4: autonomy

Objective: the engine observes a page, acts on it, verifies the result and resumes a task after a restart.

Workstreams: snapshot and AX refs, locator chains, actions, task runner, checkpoints, scheduler, guardrails, challenge detection.

Exit evidence: twelve fixture flows pass twenty runs each; resume after a kill; concurrent profiles within the memory budget; guardrails stop disallowed domains and budgets; challenge fixtures raise and hand off.

Decisions: planner package boundary, action schema freeze, concurrency limits.

Round budget: 12.

### S5: compatibility and plugins

Objective: 0.1 scripts run through a deprecated shim, a browser can be installed and verified, and solver and proxy providers plug in.

Workstreams: legacy shim, install command, Solver and ProxyProvider protocols.

Exit evidence: the 0.1 README example runs with deprecation warnings; install verifies a SHA-256; protocol stubs pass tests.

Round budget: 6.

### S6: verification and release candidate

Objective: measured results, documentation and a release candidate.

Workstreams: benchmark harness, competitor runs on this hardware, doctor HTML report, docs and migration guide, 1.0.0rc1.

Exit evidence: benchmark JSON published with method and the caveat that it ran without residential exits; doctor report; docs build; RC wheel installs.

Round budget: 8.

### S7: release

Human gate. The agent prepares the changelog, tag and CI publish workflow, and stops before PyPI.

### S8: 1.1 backlog

Workers, IME, Wayland, downloads, TLS check, fleet agents, self-healing locators. Each item creates its own goal.

### S9: patched Chromium

Human gate. Separate repository, build hardware, signing, release train. The engine consumes a signed manifest and refuses a build without provenance.

## Starting state

S0 is complete: transport, API, profiles, identity core, CI and the draft pull request. S1 is not started. No stage goal is active until the human allows the run.

## Authorized run (2026-12-05)

- Scope: Linux x86_64, Chrome only, X11 input. Other platforms raise Unsupported.
- Contingencies approved: a missed doctor gate defers the patched browser and ships documented gaps; a missed autonomy gate cuts to eight flows; the benchmark is published as indicative; stage pull requests may be squash-merged when CI and stage evidence pass.
- PyPI publishing is approved once a token is available. The file named `pypi_token.txt` was not present at the start; the run stops before publishing if it stays missing.
- S8 includes the 1.1 backlog except the fleet items, which need real proxies and accounts.
- S9 is open source and unsigned, on this hardware. It remains a separate gate because Chromium builds need more RAM and disk than this machine comfortably has.
- Hard limits remain: no committed secrets, no third-party customer targets, no spend, no silent stage changes.

## Post-1.0 stages

The 1.0 run closed at S8. These stages continue the roadmap and carry their own gates.

| Stage | Scope | Autonomy | Gate |
|---|---|---|---|
| S10 | 1.1.0 release: version, changelog, tag, PyPI, GitHub release | A, complete | install verification |
| S11 | 1.2 backlog: worker injection runtime, TLS/JA3 harness, detector survey | A, complete | tests and a decision record per item |
| S12 | Enterprise scenarios, local scenario checker, detached-worker and headless hardening, releases 1.2.2 to 1.3.3 | A, complete | tests, detector records and decision records |
| S13 | Production validation with real proxies, accounts and targets | C, not started | human-owned assets and risk acceptance |
| S14 | Patched Chromium 2.0 | C, not started | 32 GB of RAM or a cloud budget, plus release approval |

S10 through S12 are complete. S12 was numbered before the enterprise work; the original table called it production validation, so this row now records the work that actually ran and the human-gated stages move to S13 and S14. S13 cannot start without real exits and accounts, and S14 cannot start without hardware or spend.
