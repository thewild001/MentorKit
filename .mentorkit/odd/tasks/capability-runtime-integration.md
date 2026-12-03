# Capability Runtime Integration — Phase 7

## Status

**Status: complete — OpenCode read-only reference adapter implemented and cross-platform CI passed.**

## Objective

Integrate the runtime-neutral capability control plane with the first real agent runtime, OpenCode, without weakening ODD, authorization, or the execution boundary. Establish a reusable adapter contract and conformance tests so later runtime adapters can reuse the same semantics.

## Specs

### S1 — ODD remains authoritative

- Runtime integration is subordinate to `.mentorkit/odd/CONTRACT.md` and ` .mentorkit/capabilities/runtime/CONTRACT.md`.
- The runtime may request discovery, selection, and resolution; it cannot redefine policy or scope.
- A selected or resolved capability is not authorized.
- No runtime tool, prompt, skill, or model-generated value may mint an authorization decision or access the signing authority.

### S2 — Reference runtime and transport

- OpenCode is the first reference runtime because MentorKit already ships its primary cross-platform helper, native skills, and agent configuration for it.
- Integrate through OpenCode's native MCP client/server boundary rather than adding OpenCode dependencies to the runtime-neutral `capabilities` package.
- Keep the MCP transport and protocol layer isolated from the capability domain API.
- Implement only the OpenCode-required MCP JSON-RPC subset (`initialize`, `ping`, `tools/list`, `tools/call`) with the Python standard library. This avoids a new runtime dependency; protocol behavior is locked by transport tests. Do not claim broader MCP server support than this subset.

### S3 — Read-only capability control plane

The first OpenCode bridge exposes only:
- capability discovery and inventory diagnostics;
- deterministic selection from a request and an observed inventory;
- resolution of a selected descriptor against the same inventory snapshot and explicit inputs.

The bridge must return bounded, structured, non-secret results. It must not expose raw evidence payloads, authorization keys, feedback rationale, or arbitrary filesystem/network access.

### S4 — Execution remains closed until trusted authorization is integrated

- Do not expose an executable MCP tool in this increment.
- Do not instantiate or expose `HMACAuthorizationAuthority` in the agent-facing process.
- Do not interpret an MCP tool call, OpenCode approval, skill activation, or model intent as a signed ODD authorization decision.
- The existing executor remains available only to trusted host-side callers that already possess a valid plan-scoped authorization decision.
- Add explicit tests proving the bridge cannot execute, authorize, or mutate repository state.

This is a deliberate security boundary, not a temporary success claim. A later execution increment requires a reviewed design for trusted user approval, key custody, authorization issuance, replay protection across process boundaries, and runtime-enforced permissions.

### S5 — Adapter portability and observability

- Define a narrow runtime adapter surface independent of OpenCode-specific transport details.
- Add conformance tests for successful and failed discovery, invalid requests, partial inventory, stale selections, invalid inputs, and deterministic output.
- Errors must be typed and safe; internal exceptions and secrets must not cross the runtime boundary.
- Runtime availability must not change capability eligibility or ranking semantics.

### S6 — Documentation and installation

- Document OpenCode MCP configuration, launch command, environment requirements, and supported operations.
- Keep installation opt-in and non-destructive; preserve unrelated OpenCode configuration.
- Update the root README, capability package guide, and capability contract where their claims change.
- Do not claim runtime execution support until a trusted authorization path and end-to-end execution test exist.

## Tasks

- [x] T1 — Inspect the current capability contracts, executor, lifecycle, OpenCode helper, and dependency strategy.
- [x] T2 — Select OpenCode as the reference runtime and define the fail-closed read-only integration boundary.
- [x] T3 — Implement the runtime-neutral bridge facade and strict request/response contracts.
- [x] T4 — Implement the OpenCode MCP transport adapter without coupling it to the capability core.
- [x] T5 — Add protocol, domain, security-boundary, and cross-platform conformance tests.
- [x] T6 — Add opt-in OpenCode MCP configuration/verification without overwriting user settings.
- [x] T7 — Update capability contract, package README, root README, and runtime documentation.
- [x] T8 — Run all applicable unit, integration, and platform CI checks; inspect the final diff.
- [x] T9 — Record commit and CI evidence; close this ODD task.

## Verification evidence

- Implementation head: `9827f07ba5625fa6b547eca0d14a29c4b76ad9f5`.
- GitHub Actions: [run 46800244467](https://github.com/thewild001/MentorKit/actions/runs/46800244467) — success across all ten jobs.
- Ubuntu unit suite: 140 tests, 139 passed, 1 intentionally skipped.
- MCP subprocess smoke passed on Ubuntu, macOS, and Windows.
- Six selective context installation jobs and Windows selective installation passed.

## Verification

Required:
- Unit tests for every facade operation and validation/error path.
- MCP initialize, tools/list, and tools/call protocol tests using an in-memory or subprocess transport.
- Negative tests proving no execute/authorize tool is advertised and no HMAC authority is reachable from the bridge.
- Tests proving malformed or oversized input is rejected and tool responses do not expose secrets or raw feedback rationale.
- Existing capability tests remain green.
- Linux, macOS, and Windows CI for the bridge and installer/configuration paths.
- Documentation claims match the actual advertised tools and runtime behavior.

## Log

- Initial repository state: `feat/capability-system-contract` at `12d9a94fcfdc5c97bb8be09e6ffc5f54748bd0df`; 47 commits ahead of `main`, 0 behind.
- Work is isolated on `feat/capability-runtime-integration`.
- The existing executor has a plan-scoped HMAC authorization boundary, but no trusted ODD approval-to-signing integration or durable cross-process replay store. Therefore the first runtime bridge is intentionally read-only.
- The installer configuration merge was hardened to preserve both the existing codebase-memory MCP entry and user-defined capability MCP environment values.
- CI run `46799736603` passed on the earlier bridge state (Ubuntu, macOS, Windows, six selective context jobs, and Windows selective installation). New installer preservation and additional adversarial tests are awaiting the latest CI run.
- Recent corrective commits: `32b93a1` (isolate config key), `73d2bad` (valid JSON newline), `7bb8f27` (config preservation tests), `55efac1` (decouple bridge setup from codebase-memory), `3d4ebc1` (partial inventory and dependency tests).

## Delivery

No pull request, merge, deployment, or change to `main` is included in this task.
