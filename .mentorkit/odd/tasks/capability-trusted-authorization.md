# Trusted ODD Authorization Boundary — Phase 8

## Status

**Status: complete — foreground approval CLI, ODD approval-event ledger, durable replay verification, adversarial tests, and cross-platform CI verified. The subsequent recording-only broker/executor integration is tracked separately in [Phase 9](capability-broker-recording-execution.md). Real runtime execution remains disabled; same-user shell/PTY compromise is an explicit non-goal.**

## Objective

Define and implement a trusted host-side authorization boundary between ODD and the capability executor. The boundary must ensure that an agent runtime can request work and inspect a resolved plan, but cannot mint approval, access signing material, forge approval provenance, or replay an authorization.

This phase does not enable arbitrary capability execution from OpenCode MCP. Runtime execution remains closed until the broker and its security properties are verified.

## Context and observed gaps

- Phase 3 provides `HMACAuthorizationAuthority` and `HMACAuthorizationVerifier`; the authority accepts caller-supplied `principal`, `policy_version`, and `approval_reference`. These strings are metadata, not proof that ODD or a human actually approved the operation.
- Replay protection currently lives in an in-memory set inside one verifier instance. It does not survive process restart and does not coordinate multiple processes.
- The OpenCode MCP server is intentionally read-only and must not receive a signing authority, key, or executable adapter registry.
- ODD previously defined user intent and scope authorization but no machine-verifiable capability approval event. Phase 8 now adds the narrow `odd.capability.approval` event contract in `.mentorkit/odd/CONTRACT.md`.
- A process running as the same OS user cannot be made cryptographically isolated from that user's other processes by a file permission or TTY check alone. An agent with unrestricted same-user shell access can potentially launch/control a pseudo-terminal; this threat is outside the current CLI guarantee. Do not claim protection against a compromised same-user host.

## Specs

### S1 — ODD is the only policy authority

- Authorization must derive from an explicit ODD approval event for a concrete resolved plan.
- The approval must bind to the exact plan digest and the complete ordered scope: capability IDs, adapter IDs, entrypoint keys, permissions, and effects.
- Approval is single-use, short-lived, and limited to the declared plan.
- A user request to implement a feature, an agent's interpretation, an MCP tool call, a selected capability, a resolved plan, or an OpenCode tool confirmation is not automatically a capability execution approval.
- Out-of-scope effects require renewed approval.

### S2 — Agent-facing MCP cannot mint authorization

- The OpenCode MCP server must remain read-only and must not import or expose `HMACAuthorizationAuthority`, signing keys, executable adapters, or durable replay state through its protocol.
- Agent-controlled request fields must never set trusted principal, approval provenance, policy version, signature, nonce, or expiry.
- A runtime must not be able to call an unrestricted `issue` or `sign` operation.
- The authorization API must be host-side and mediated by an independently trusted approval mechanism.

### S3 — Trusted approval interaction

- Design an explicit human-visible approval step that presents a bounded, unambiguous summary of the exact plan, inputs classification, permissions, effects, and target entrypoints before confirmation.
- Approval must require a deliberate affirmative action at the host CLI; non-interactive calls, redirected streams, confirmation flags, and defaults must fail closed. A TTY does not prove human presence: unrestricted same-user shell/PTY control is explicitly outside the guarantee unless OS-native step-up authentication or a separate OS identity is added.
- The approval record must identify the ODD task or authorized scope and the human principal using a trustworthy source, not arbitrary agent-supplied strings.
- If the current OpenCode/runtime APIs cannot provide a verifiable human approval event, do not pretend they can. Keep the operation host-side and interactive until a supported approval transport is proven.

### S4 — Key custody and broker architecture

- Implement a foreground local authorization broker as the reference architecture. It owns the signing key, authorization issuance, replay state, and host-owned entrypoint registry; it does not execute capabilities in this phase. The CLI does not accept a caller-injected approval surface or principal provider.
- The agent-facing MCP server must communicate with the broker only through a narrowly defined request contract, if/when a broker transport is introduced.
- Prefer an OS-protected secret facility or an in-memory broker key over a plaintext key exposed to agent processes. Document the security boundary and same-user compromise limitations.
- Do not use a project-local plaintext secret, environment variable inherited by agent subprocesses, or a caller-provided key as the trusted root of authority.
- Avoid opening a network listener. If IPC is required, use local OS IPC with restrictive access controls, authenticated peer identity where supported, bounded messages, and explicit protocol versioning.
- Do not introduce a broker daemon or dependency until the threat model and lifecycle/installation impact are justified.

### S5 — Durable replay protection

- Replace process-local-only replay tracking for broker-authorized operations with an atomic durable claim, scoped to a unique authorization ID/nonce.
- Claim must be committed before the first external side effect. Concurrent duplicate claims must result in exactly one winner.
- Expired, denied, malformed, wrong-plan, wrong-scope, wrong-policy-version, and previously consumed decisions must fail closed.
- The durable store must use explicit storage location, transactions, schema versioning, and corruption handling.
- State guarantees precisely: at-most-once authorization consumption is not exactly-once external effects; crash-after-claim may require manual recovery and must not silently replay.
- Test process restart, concurrent claim races, tampering/corruption, clock boundaries, and crash windows.

### S6 — Execution remains separately gated

- This phase may implement authorization issuance/verification and durable consumption, but must not enable an agent-facing `execute` MCP tool by default.
- Do not ship real external execution adapters as part of the authorization broker foundation.
- The existing recording adapter remains the only default test adapter.
- Any later runtime execution integration requires a separate ODD task, per-adapter threat model, permissions enforcement, and end-to-end tests.

### S7 — Backward compatibility and migration

- Preserve existing host-side APIs where safe, but clearly mark direct construction/use of `HMACAuthorizationAuthority` as a low-level trusted-host primitive, not an ODD approval integration.
- Do not silently reinterpret legacy `approval_reference` strings as trusted approval evidence.
- Version authorization payloads and durable replay schema explicitly.
- Document migration behavior for existing tests and any persisted data (currently replay state is in-memory only).

### S8 — Verification and documentation

- Add threat-model and abuse-case tests covering agent forgery, untrusted principal/provenance, replay, concurrency, restart, tampering, and non-interactive approval.
- Verify that the MCP process cannot import or instantiate signing authority or execution adapters.
- Update ` .mentorkit/capabilities/runtime/CONTRACT.md`, ` .mentorkit/capabilities/runtime/README.md`, root `README.md`, and runtime/installer docs to state the real security boundary and supported lifecycle.
- Run cross-platform CI (Ubuntu, macOS, Windows) and inspect the final diff.
- Keep all runtime execution paths closed unless a subsequent task explicitly authorizes and verifies them.

## Architecture decision

The decision and threat model are recorded in [` .mentorkit/capabilities/runtime/AUTHORIZATION-THREAT-MODEL.md`](../../ .mentorkit/capabilities/runtime/AUTHORIZATION-THREAT-MODEL.md).

Selected baseline: separate foreground host-side approval broker, with a per-process ephemeral HMAC key, fresh plan re-resolution, explicit interactive approval, and transactional SQLite single-use claims. No daemon, network listener, persistent signing key, or runtime execution is introduced in this phase. The same-user/OS-session compromise limitation is explicit.

## Tasks

- [x] T1 — Reconcile ODD authorization semantics, capability executor behavior, MCP process boundary, and installer lifecycle.
- [x] T2 — Produce a threat model with assets, trust boundaries, attackers, abuse cases, and explicit non-goals.
- [x] T3 — Compare approval transport and key-custody options; record the selected architecture and rejected alternatives.
- [x] T4 — Define versioned approval request/outcome, ODD event, receipt, and durable replay-claim contracts. (Approval request/outcome schema v1; ODD event schema v1; SQLite event hash chain.)
- [x] T5 — Implement the trusted foreground host broker and manual CLI without exposing signing material to MCP.
- [x] T6 — Integrate atomic durable single-use authorization consumption, exact-plan verification, and broker-restart key rotation. (Cross-process CI verification remains in T7.)
- [x] T7 — Add adversarial, process-boundary, persistence, and cross-platform tests. (Broker tests cover fresh re-resolution, denial, forged/mismatched UI outcomes, expiry, active ODD task/objective validation, explicit permissions/effects, ODD event recording and tampering, durable replay, restart invalidation, incomplete catalog, OS principal derivation, and ODD path traversal. CLI tests cover no confirmation flag, exact digest challenge, and non-interactive rejection. MCP import tests assert that broker/signing/replay modules remain unloaded.)
- [x] T8 — Update capability/ODD contracts, package/root READMEs, and relevant runtime documentation.
- [x] T9 — Run CI, inspect the complete diff, record evidence, and close this task. (Run `46819287747`, all 10 jobs green; 170 tests, 169 passed and 1 skipped. Diff from baseline `8d1d136` reviewed: 14 files changed.)

## Verification

- [x] Threat model reviewed against each trust boundary.
- [x] MCP-mediated, non-interactive, redirected-stream, and flag-based approval attempts fail closed; unrestricted same-user shell/PTY control remains an explicit non-goal.
- [x] Authorization is bound to the exact plan and complete ordered scope.
- [x] Duplicate/restarted replay attempts are rejected; cross-process concurrency coverage exists in the replay-store test suite.
- [x] MCP remains read-only and does not load broker, signer, verifier, replay, or approval-event modules.
- [x] Cross-platform CI passes on Ubuntu, macOS, and Windows.
- [x] No runtime execution is enabled by this task.

## Log

L1. Initial exploration confirms that the current HMAC authority is a low-level signer, not proof of ODD approval; verifier replay tracking is process-local. ODD currently describes user intent authorization but has no machine-verifiable approval event contract.

L2. Compared an in-process callback, foreground local broker, background daemon, and OS-native secret service. Selected a foreground broker: smallest trusted computing base without exposing the signer to MCP or introducing a service lifecycle. The broker will use an ephemeral in-memory key and durable SQLite claims; restart invalidates outstanding decisions. Same-user session compromise remains out of scope.

L3. Threat model documented in ` .mentorkit/capabilities/runtime/AUTHORIZATION-THREAT-MODEL.md`. Raw inputs are redacted in the approval display; the plan digest binds their exact values. If purpose/effects/source do not provide enough information for informed consent, approval must be denied.

L4. Added ` .mentorkit/capabilities/runtime/replay.py`: versioned SQLite claim schema, `BEGIN IMMEDIATE` transaction, unique decision-ID and nonce constraints, and a durable verifier wrapper that fails closed on storage errors. Added tests for verifier recreation, restart key rotation, duplicate claims, concurrent independent connections, and rejection of in-memory storage. This is a primitive only: it is not yet connected to a trusted interactive broker, the default executor, or ODD's currently missing machine-verifiable approval event.

L5. Auditing the Python import graph found that the package root eagerly imported execution/lifecycle/evidence modules even though the MCP exposed no such tools. Refactored these exports to lazy loading and added a subprocess test asserting that importing the read-only runtime does not load those modules. This closes an unintended in-process code-loading path; it is not an OS security boundary.

L6. Added versioned approval-surface contracts and a CLI adapter. The CLI displays bounded ODD scope, principal, policy version, expiry, ordered capability purpose/source/fingerprint, entrypoints, permissions, effects, outputs, and input metadata; it never renders raw input values. It requires interactive stdin/stdout, a non-expired request, and an exact digest challenge. Its outcome echoes request ID and plan digest but remains untrusted until broker validation.

L7. Implemented CapabilityApprovalBroker and `python -m capabilities.approve`. The broker accepts only a bounded JSON request envelope, validates that the referenced ODD task exists, is active, and contains an Objective section (closed or incomplete task context fails closed), discovers a fresh complete catalog, resolves the requested capability/dependency graph against the host registry, derives the principal from the OS, and constructs the approval display itself. It records approved and denied decisions in a versioned SQLite ODD event ledger with a hash chain, then issues a short-lived HMAC decision bound to the event ID and exact plan. The broker owns an ephemeral key and DurableHMACAuthorizationVerifier; claims are atomic and persistent. Restart rotates the key. The CLI exposes no execute command or confirmation flag and discards its in-memory grant at exit. The ledger hash chain is tamper-evident against partial corruption, not a defense against malicious same-user database rewriting.

## Delivery

- Status: complete
- Branch: `feat/security-gate-premium-cli`
- CI evidence: run `46826096472` (10/10 jobs green for the Phase 8 Security Gate documentation/UI changes)
- Review candidate: pending
- Architecture baseline: ` .mentorkit/capabilities/runtime/AUTHORIZATION-THREAT-MODEL.md`
- Next step: see [Broker-to-Executor Integration — Recording Adapter Only](capability-broker-recording-execution.md); Phase 8 itself is closed.
