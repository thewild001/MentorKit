# Capability Evidence & Feedback

- Status: complete
- Phase: 5 — Evidence & feedback
- Branch: `feat/capability-system-contract`
- Parent work: `.mentorkit/odd/tasks/capability-execution-lifecycle.md`
- Base commit: `bb86f195b33fd21bd24146299c4a8b4b03f7594c`
- Scope: execution correlation, validated output contracts, append-only evidence, integrity verification, and explicit attributable feedback.

## Objective

Make capability executions auditable across their lifecycle without weakening ODD authorization, leaking sensitive inputs, or allowing feedback to mutate trusted policy or capability metadata.

## Non-goals

- No remote evidence service, external database, or mandatory runtime integration.
- No distributed exactly-once guarantee or cross-process authorization replay protection.
- No automatic policy, ranking, trust, descriptor, or authorization updates from feedback.
- No storage of raw inputs, credentials, idempotency keys, adapter exceptions, or untrusted summaries.
- No claims that a local hash chain is tamper-proof against an actor able to rewrite the entire store.

## Design decisions

1. **Execution correlation.** Every execution has an opaque execution ID. Evidence records bind the execution ID to the canonical plan digest, capability/version/fingerprint, lifecycle event sequence, and terminal outcome. Correlation IDs are metadata, never authorization.
2. **Output contract.** Capability descriptors may declare a deliberately small JSON-compatible output schema. The lifecycle adapter outcome may carry structured output; output is validated before success is recorded. Unsupported schema constructs fail closed. Raw output is not persisted by default; evidence stores validation status and a digest.
3. **Append-only local evidence.** Provide a standard-library SQLite store with transactional append, unique event IDs/sequences, canonical serialization, and a per-execution hash chain. The store is opt-in and caller-owned; no hidden default filesystem location is created.
4. **Integrity semantics.** Verify sequence continuity, previous-hash linkage, and record hashes on read. This detects accidental or partial tampering, not malicious full-store rewrite or rollback. No cryptographic signing key or external trust anchor is invented.
5. **Atomicity.** Persist a complete execution evidence batch in one transaction. Duplicate execution/event identities are rejected. Partial execution and failed terminal outcomes remain evidence; an incomplete batch is not presented as a completed audit trail.
6. **Feedback provenance.** Feedback requires an explicit actor, category, target execution, and bounded textual rationale. It references evidence but cannot alter descriptors, trust, policy, ranking weights, permissions, or authorization decisions.
7. **Redaction.** Evidence excludes raw inputs, output payloads, credentials, signatures, nonces, idempotency keys, adapter exception text, and arbitrary adapter summaries. Only normalized identifiers, lifecycle transitions, result codes, timestamps/durations, schema-validation status, and digests are eligible.
8. **ODD supremacy.** ODD remains the authority for scope, approval, policy, and closure. Evidence supports review; feedback is a human-attributed observation, not an instruction to self-modify.

## Acceptance criteria

- [x] E1 — Add optional output schema declarations to descriptors and include them in descriptor fingerprints and plan integrity digests.
- [x] E2 — Add strict JSON-compatible output validation with bounded supported schema semantics and fail-closed behavior.
- [x] E3 — Extend lifecycle outcomes with optional structured output and validate it before marking a step successful.
- [x] E4 — Add immutable evidence records with stable execution/correlation IDs and ordered lifecycle event references.
- [x] E5 — Implement an opt-in SQLite evidence store with transactional append-only semantics and per-execution hash-chain verification.
- [x] E6 — Persist success, failure, cancellation, timeout, and partial execution evidence without persisting sensitive payloads.
- [x] E7 — Add explicit, attributable, bounded feedback records linked to existing evidence; feedback must not mutate policy or capability state.
- [x] E8 — Test tampering, duplicate/replay writes, transaction atomicity, redaction, output-schema validation, partial failures, and feedback isolation.
- [x] E9 — Update the capability contract, package guide, root README, and this ODD task.
- [x] E10 — Run full cross-platform CI and close this task only with successful evidence.

## Tasks

- [x] T1 — Inspect the Phase 1–4 descriptor, plan digest, execution lifecycle, CI, and documentation contracts.
- [x] T2 — Record the phase design and security boundaries before implementation.
- [x] T3 — Implement output schema declarations, fingerprint/digest binding, and strict validation.
- [x] T4 — Implement immutable execution evidence and correlation model.
- [x] T5 — Implement the opt-in SQLite evidence store, atomic append, and hash-chain verification.
- [x] T6 — Implement explicit attributable feedback with policy-isolation guarantees.
- [x] T7 — Add adversarial and lifecycle integration tests.
- [x] T8 — Update all relevant documentation.
- [x] T9 — Run and inspect full CI on Linux, macOS, and Windows; close with run ID and commit evidence.

## Verification log

- Base branch head: `bb86f195b33fd21bd24146299c4a8b4b03f7594c`.
- Phase 4 final CI: [run 46792886075](https://github.com/thewild001/MentorKit/actions/runs/46792886075), all jobs successful on Linux, macOS, and Windows.
- Implementation commits: 8b3e0c6c8ab661902b539ac42abdd6035050dde0 (output contracts), 183a45b98aeb2fe3cc4b699049806bfe6659df04 (SQLite evidence), 464475b89c52739bbd5efab44d0c1d06562aee72 (append-only guards and feedback-chain verification).
- All acceptance criteria E1–E10 and tasks T1–T9 completed.
- Code/test CI: [run 46795609679](https://github.com/thewild001/MentorKit/actions/runs/46795609679) — Ubuntu, macOS, Windows, all six context-selection jobs, and Windows selective installation passed; Ubuntu executed 112 tests (111 passed, 1 intentionally skipped).
- Final documentation CI: [run 46795710970](https://github.com/thewild001/MentorKit/actions/runs/46795710970) — all ten jobs passed across Ubuntu, macOS, Windows, and the six agent contexts.
- Final code hardening: `25dcb0d94a2020028c6d881a10ff5914951fe6c0`; final contract/documentation: `fc4bea1a6706cbf11cf75331b3f9a6761bf117ab`.
