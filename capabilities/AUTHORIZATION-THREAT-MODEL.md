# Capability Authorization — Threat Model and Architecture Decision

## Status

**Decision: foreground host-side broker implemented as an approval-only Phase 8 path. It re-resolves requests, records ODD approval events, issues ephemeral plan-scoped grants, and integrates durable replay claims. Runtime execution remains disabled.**

## 1. Security objective

A capability may execute only after a trusted host boundary obtains explicit human approval for the exact resolved plan. Agent runtimes may discover, select, resolve, and request approval, but must never mint approval, sign decisions, access signing material, or execute through the MCP bridge.

ODD remains the policy and scope authority. The host approval boundary enforces ODD; it is not a second policy engine.

## 2. Assets

| Asset | Required property |
|---|---|
| Human approval | Explicit, informed, bound to one exact plan |
| Resolved plan | Integrity, provenance, complete ordered scope |
| Signing key | Never available to agent-facing processes |
| Authorization decision | Authentic, short-lived, single-use |
| Replay state | Atomic consumption across concurrent requests |
| Adapter registry | Host-controlled, reviewed entrypoints only |
| Evidence | Minimal, append-only, no raw secrets or payloads |

## 3. Trust boundaries

1. **Agent runtime / MCP process — untrusted requester.** Model output, tool arguments, descriptor metadata, and files it creates are untrusted. It may request a plan or request approval, but cannot grant it.
2. **Capability catalog — untrusted until validated.** Descriptors are parsed, fingerprints recomputed, and entrypoints resolved through a host-owned allowlist. Repository location alone does not confer trust.
3. **ODD policy context — policy authority.** Scope and task semantics come from ODD. A task file is context, not proof of human approval; an agent can edit repository files.
4. **Host approval broker — trusted computing base.** It owns plan re-resolution, human approval, issuance/verification, replay claims, and (only in a later phase) execution.
5. **Human approval surface — trusted interaction boundary.** The user sees the exact capability/version, source fingerprint, ordered dependencies, adapter/entrypoint, permissions, effects, ODD task/scope reference, and bounded input summary before confirming.
6. **Operating system / user session — local trust root.** A compromised OS account, terminal, desktop session, or same-user malware is outside the guarantee.

## 4. Threats and mitigations

| Threat | Mitigation |
|---|---|
| Prompt injection asks agent to self-authorize | No signer/key/execute operation in MCP; host approval required |
| Agent forges principal or approval reference | Principal derived from OS identity; approval provenance created only after host confirmation |
| Agent changes a plan after approval | Broker independently re-discovers and re-resolves; approval binds canonical plan digest and complete ordered scope |
| Stale descriptor or catalog | Fresh inventory and fingerprint checks; stale requests rejected |
| Descriptor names arbitrary command/path/URL | Host-owned adapter/key allowlist; no shell/path/URL entrypoints |
| Duplicate/concurrent use | Atomic SQLite uniqueness claim in a transaction before any external effect |
| Broker restarts with outstanding grants | Per-broker ephemeral signing key; restart rotates key and invalidates outstanding grants |
| Database corruption/tampering | Schema/integrity checks and fail-closed behavior; restrictive local permissions |
| Agent invokes approval non-interactively | Active interactive host surface required; pipes, redirected input, defaults, and confirmation flags rejected |
| Malicious same-user process controls terminal or DB | Explicitly out of scope; same-user compromise can control the local session and files |

## 5. Architecture decision

### Selected: separate, foreground host-side approval broker

Authorization must not live in the OpenCode MCP process. The first broker should be a foreground host command, not a background daemon or network service. It will:

- accept only a bounded approval request, then independently re-discover and re-resolve it against the current catalog;
- derive the principal from the OS session, never from agent-supplied strings;
- display a human-readable approval screen for the exact plan and complete ordered scope;
- require deliberate affirmative confirmation from the active host interaction surface; non-interactive, piped, default, and agent-provided confirmation values fail closed;
- create an internal decision bound to canonical plan digest, complete scope, policy version, ODD task/scope reference, principal, issue/expiry times, and unique nonce;
- hold a per-broker ephemeral HMAC key in memory only; never persist it, pass it through environment variables, return it to MCP, or write it into the repository;
- persist atomic single-use consumption claims in an explicit SQLite database with uniqueness constraints and transactions;
- invalidate all outstanding decisions when the broker exits or restarts, because the ephemeral signing key is not persisted;
- keep trusted adapters and any later execution inside the broker, not the MCP server.

An agent may prepare an untrusted request file, but there is no MCP approval tool. The user must launch the broker manually from a separately opened terminal; only the broker's visible host interaction can produce the approval event. If a future runtime provides a verifiable human approval event, it may be evaluated as an alternative transport; a normal MCP tool confirmation is not assumed to be such an event.

### Approval rendering and inputs

- Show capability ID/name/version, source and descriptor fingerprint, dependency order, adapter/entrypoint key, permissions, effects, declared outputs, ODD task/scope reference, and plan digest.
- Never print raw input values by default. Show field names, declared types, bounded lengths, and stable short fingerprints. The plan digest binds the actual values, but hashes are not encryption: low-entropy inputs may be guessed offline. Credentials and low-entropy secrets are prohibited as request-file inputs.
- Escape terminal control characters and cap all descriptor-authored display text; treat it as untrusted.
- Clearly state that input values are redacted. If the user cannot meaningfully approve the capability from its reviewed purpose/effects/source, deny it rather than treating a digest as informed consent.

### Rejected alternatives

- **In-process approval callback:** not an independent trust boundary if agent-controlled code can substitute the callback or call the signer.
- **Background daemon now:** adds lifecycle, IPC authentication, stale process, upgrade, and cross-platform service complexity before a verified need. Local OS IPC can be added later under a separate review; no network listener.
- **Persistent HMAC key in Phase 8:** transferable tokens are unnecessary. A per-process ephemeral key avoids project secrets, inherited environment secrets, and OS-keyring dependencies. Decisions are valid only within the broker lifetime.

## 6. Replay and crash semantics

- Verify signature, expiry, exact plan digest, complete ordered scope, principal, policy version, and broker instance before claiming.
- Atomically claim the decision identity and nonce in SQLite with a uniqueness constraint.
- Commit the claim before the first external effect.
- Duplicate or concurrent claims fail closed.
- If the broker crashes after claiming but before/during an effect, do not replay automatically. Require a new human approval and a manual ODD recovery decision.
- This is at-most-once authorization consumption, not exactly-once execution or rollback.
- A restart creates a new broker instance ID and ephemeral key; all prior outstanding decisions become invalid.

## 7. Guarantees and limitations

This design targets prompt injection, agent-controlled authorization fields, stale-plan substitution, ordinary concurrent replay, and accidental reuse of old decisions.

It does not protect against an agent with unrestricted same-user shell execution that can invoke the broker or control a pseudo-terminal; a compromised OS account, kernel, terminal, desktop session, broker binary, or same-user malware; a user approving a malicious but accurately displayed capability; semantic misclassification of declared permissions/effects; exactly-once external effects; rollback; or recovery after a crash in the effect window. A stronger guarantee requires OS-native step-up authentication or a broker running under a separate OS identity.

SQLite permissions and hash/integrity checks are defense in depth, not a trust anchor against a same-user attacker.

## 8. Implementation sequence

1. Define immutable, versioned host approval request/outcome, event, and receipt contracts. (Implemented.)
2. Add a foreground broker entrypoint that rejects non-interactive invocation and has no confirmation flag/value in arguments or environment. (Implemented.)
3. Re-resolve requests from a fresh complete inventory; never trust a deserialized agent-provided ResolutionPlan. (Implemented.)
4. Add safe approval rendering and terminal-control escaping. (Implemented.)
5. Integrate an explicit SQLite ODD event ledger and durable replay claims with schema versioning and transactions. (Implemented; cross-process CI verification remains.)
6. Keep the HMAC authority private to the broker and rotate its in-memory key on every broker start. (Implemented.)
7. Keep execution disabled in MCP and CLI. (Implemented.)
8. Verify process separation, restart invalidation, concurrency, tampering, and supported operating systems. (In progress.)

## 9. Current implementation status

CapabilityApprovalBroker owns the HMAC authority, durable verifier, SQLite claim store, and ODD approval-event ledger. Its principal comes from the OS API/account database; the policy version is broker-owned. The request envelope cannot supply either value, the expiry, signature, nonce, or a precomputed plan. The broker creates a fresh complete inventory and resolves the requested capability and dependencies against the host registry before presenting the approval screen.

The ODD event ledger stores approved and denied decisions with the exact plan digest, ordered capability scope, OS principal, policy version, ODD task reference, timestamp, and broker instance. Rows are append-only through the API and linked by a SHA-256 hash chain. This detects accidental corruption and partial edits; it does not authenticate the ledger against a malicious same-user process that can rewrite the full database.

The HMAC key is generated in memory for each broker process. The returned authorization decision is short-lived and references the persisted ODD event. DurableHMACAuthorizationVerifier validates the exact plan and claims the decision ID and nonce atomically in SQLite. Restart rotates the key and invalidates outstanding decisions. The approval CLI does not invoke the executor and discards the grant when it exits; no runtime or external execution is enabled.

## Package import boundary verification

The `capabilities` package now lazily loads `execution`, `lifecycle`, and `evidence` modules. Importing `capabilities.runtime` for the read-only bridge does not load the HMAC authority, verifier, lifecycle executor, or evidence store. A subprocess regression test asserts this import boundary. This is a Python module-loading boundary, not OS-level isolation against a compromised same-user process.


## CLI approval surface implementation boundary

The CLIApprovalSurface (schema v1) requires TTY-backed input/output, strips terminal control/format characters, redacts raw inputs, and requires an exact digest challenge. Its outcome echoes the request ID and digest but remains untrusted until the broker checks the binding and records the ODD event. TTY detection rejects redirected streams but cannot prove terminal independence or human presence. The user must explicitly start the broker from a separately opened terminal. Broker-side re-discovery, principal derivation, ODD event persistence, signing, and durable claim integration are implemented; end-to-end OS process isolation remains a manual/platform validation item.
