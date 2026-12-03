# Capability Execution Lifecycle

- Status: active
- Phase: 4 — Execution lifecycle
- Branch: `feat/capability-system-contract`
- Parent work: `.mentorkit/odd/tasks/capability-execution-interface.md`
- Scope: execution state machine, cooperative cancellation, deadlines/timeouts, bounded retries, and idempotency boundaries.

## Objective

Extend the Phase 3 execution boundary into an explicit, observable lifecycle without weakening ODD authorization or introducing unsafe assumptions about stopping arbitrary adapter code.

## Non-goals

- No real agent/runtime adapters.
- No shell, process, network, or filesystem execution.
- No persistent evidence/feedback store (Phase 5).
- No distributed scheduler or durable replay/idempotency database.
- No hard thread/process preemption of arbitrary Python adapter code.
- No automatic authorization or retry after a consumed authorization decision.

## Design decisions

1. **Explicit state machine.** Execution states are `PENDING`, `RUNNING`, `RETRY_WAIT`, and terminal `SUCCEEDED`, `FAILED`, `CANCELLED`, `TIMED_OUT`. Transitions are validated centrally; terminal states cannot transition.
2. **Cooperative cancellation.** A thread-safe cancellation token and execution context are passed to each adapter. Adapters must poll/check cancellation and deadline. The executor checks before and after each invocation. Python cannot safely force-stop an arbitrary blocking adapter; timeout is cooperative, not hard preemption.
3. **Deadline budget.** One monotonic deadline covers the whole plan, not a fresh timeout per step. Invalid, non-finite, boolean, zero, or negative timeout values are rejected. No wall-clock timestamps are used for elapsed-time measurement.
4. **Bounded retries.** Retries are opt-in and bounded. An adapter outcome must explicitly mark a failure retryable; only a capability explicitly declared idempotent and an adapter that declares idempotency support may be retried. Default attempts = 1. Cancellation, timeout, authorization, validation, and non-retryable failures are never retried.
5. **Stable idempotency key.** Every invocation attempt for the same capability within one execution of a plan receives the same opaque key derived from a unique execution ID, canonical plan digest, and capability identity. A separate execution receives a new key. The adapter is responsible for enforcing it at the external effect boundary. This key is not authorization and does not grant permission.
6. **Authorization remains one-shot.** Phase 3 authorization is validated and consumed once before the lifecycle begins. Retry attempts occur only inside that single authorized execution and exact plan scope; no new authorization is inferred or minted.
7. **No false guarantees.** The lifecycle records requested cancellation and terminal outcomes. It does not claim rollback, exactly-once effects, or hard cancellation. A timeout/cancel racing with an adapter's irreversible effect is reported honestly.
8. **Deterministic observability.** Immutable transition history records state, step identity, attempt number, and monotonic elapsed offset; it excludes input values, credentials, adapter exception text, and raw idempotency keys.

## Acceptance criteria

- S1: Invalid state transitions and transitions from terminal states are rejected.
- S2: The plan has one validated monotonic deadline; cancellation is observable before and after every adapter call.
- S3: A timeout/cancellation prevents subsequent steps and produces the correct terminal result.
- S4: Retry policy is bounded and defaults to no retries; only explicitly idempotent capabilities and idempotency-aware adapters can retry retryable failures.
- S5: A stable per-execution/per-plan/per-capability idempotency key is passed to all attempts; separate executions receive distinct keys; it is never exposed in results/logging.
- S6: Authorization remains plan-scoped and is consumed once; no retry path bypasses it or consumes another decision.
- S7: Structured immutable lifecycle events/results preserve partial execution and never echo sensitive inputs or adapter exceptions.
- S8: No hard-preemption, rollback, exactly-once, or durable cross-process guarantees are claimed.
- S9: Unit tests cover valid/invalid transitions, timeout, cancellation, retry boundaries, idempotency, partial failures, authorization and redaction.
- S10: Update capability contract, package guide, root README and this ODD task; close only with full CI evidence.

## Tasks

- [x] T1 — Inspect Phase 3 execution boundary, plan digest, and test conventions.
- [x] T2 — Add idempotency declaration to capability descriptors and resolved plan digest.
  - Commit: `1c03e69d2669ccf439ec8176243099dd3c20d4ab`; digest validation hardened in `eb0de2ddadec6d9fdc1e5d7107998a533d76b24f`.
- [x] T3 — Define lifecycle state machine, cancellation token, execution context, and immutable events.
  - Commit: `1514b17715dbeec0d2b47e9d10a2a1385a4c6c34`.
- [x] T4 — Implement shared deadline, cooperative timeout/cancellation, and bounded retry policy.
  - Commit: `1514b17715dbeec0d2b47e9d10a2a1385a4c6c34`; terminal failure classification in `08659413e66d7f69b8cd553d0719ab06c578c9b7`.
- [x] T5 — Bind stable idempotency keys to plan/capability and enforce retry eligibility.
  - Commits: `1c03e69d2669ccf439ec8176243099dd3c20d4ab`, `1514b17715dbeec0d2b47e9d10a2a1385a4c6c34`.
- [x] T6 — Add lifecycle, cancellation, timeout, authorization, partial-execution, retry, idempotency, and redaction tests, including distinct keys across separate executions.
  - Commits: `0dec2d553c2ee95cda557b218b44f2e78ffe4235`, `74c163a7280fedb862991dbc2e0e8a5666c35b83`, `eb0de2ddadec6d9fdc1e5d7107998a533d76b24f`.
- [x] T7 — Update package exports, capability contract, package guide, and root README.
  - Commits: `af3bcb33691aa629567f8e7d6cd7a39a93750436`, `71c00cd52012891ed89502f8d7bc5b0b9da3082e`.
- [x] T8 — Run full cross-platform CI, record evidence, and close ODD task.
  - Evidence: [GitHub Actions run 46792355908](https://github.com/thewild001/MentorKit/actions/runs/46792355908).

## Verification

- [x] S1 — Central state machine validates allowed transitions and rejects terminal-state reopening.
- [x] S2 — One monotonic deadline covers the plan; timeout inputs are finite, positive, bounded, and booleans are rejected.
- [x] S3 — Thread-safe cancellation and deadline checks run before/after adapter calls and during retry waits; cancellation/timeout prevents later steps.
- [x] S4 — Retry policy is opt-in, bounded to five attempts, and retries only retryable outcomes from explicitly idempotent capabilities on idempotency-aware adapters.
- [x] S5 — Stable per-plan/per-capability idempotency key is shared across attempts and excluded from results/events.
- [x] S6 — Phase 3 authorization is verified and consumed once before lifecycle execution; invalid/replayed decisions invoke no adapter.
- [x] S7 — Immutable events/results preserve completed steps and exclude input values, adapter summaries, raw keys, and exception details.
- [x] S8 — Cooperative cancellation limitations are explicit; no hard preemption, rollback, exactly-once, or durable distributed guarantee is claimed.
- [x] S9 — Tests cover state transitions, cancellation, timeout, retries, idempotency declaration/integrity, authorization, partial execution, and redaction.
- [x] S10 — Capability contract, package guide, root README, and public package exports updated.
- [x] Tests/checks: final lifecycle run [46792678925](https://github.com/thewild001/MentorKit/actions/runs/46792678925) — 101 tests passed, 1 intentionally skipped, independently on Ubuntu, macOS, and Windows.
- [x] Regressions: all three platform smoke jobs, all six context-selection jobs (Claude, OpenCode, Codex, Cursor, Pi, VS Code), and Windows selective installation passed.

## Log

L1. User authorized Phase 4 after Phase 3 was completed on the isolated capability-system branch.
L2. Phase 3 uses process-local authorization replay protection; Phase 4 does not claim to make it durable.
L3. Timeout and cancellation are deliberately cooperative. Hard termination of arbitrary Python adapter code is not safe or guaranteed.
L4. Retries are not equivalent to exactly-once execution. They require explicit idempotency declaration and adapter-side enforcement using a stable key.
L5. ODD remains the authority for scope and authorization; lifecycle controls execution only after the Phase 3 authorization verifier succeeds.
L6. Added `idempotent` as a strict boolean descriptor declaration, propagated into the resolved plan and canonical plan digest. The digest rejects malformed non-boolean values.
L7. Added `CapabilityLifecycleExecutor`, `LifecycleState`, `RetryPolicy`, `CancellationToken`, `ExecutionContext`, immutable lifecycle events, and a lifecycle adapter protocol. Retries require a retryable outcome, descriptor idempotency, and adapter idempotency support.
L8. Lifecycle results use fixed safe summaries rather than adapter-supplied summaries; input values, exception text, and raw idempotency keys are not copied into result/event objects.
L9. Idempotency keys were further scoped to a unique execution ID plus plan digest and capability identity. This preserves a stable key across retries while preventing a separately authorized execution of the same plan from being mistaken for a replay by the adapter.
L10. Cross-platform CI initially exposed a timing-sensitive timeout test on Windows (a 1 ms sleep-based assertion). The implementation was not changed to weaken timeout semantics; the test was made deterministic by waiting against the actual monotonic deadline and asserting that the adapter was entered.
L11. Run `46792355908` passed on Ubuntu, macOS, and Windows: 100 tests per platform, 1 intentionally skipped. All six agent context-selection jobs and Windows selective installation passed.
L12. The malformed-plan regression confirms non-boolean idempotency flags fail closed before adapter invocation.
L13. Idempotency keys include a unique execution ID, plan digest, and capability ID: attempts within one execution share the key, while separate executions of the same plan receive different keys.
L14. Final run `46792678925` passed on Ubuntu, macOS, and Windows: 101 tests per platform, 1 intentionally skipped. All six agent context-selection jobs and Windows selective installation passed.
L15. Closed this ODD work unit after final cross-platform CI evidence.

## Delivery

- Status: complete
- Branch: `feat/capability-system-contract`
- Final implementation commit: `fb2bbd3b8139471a59db95622a4c7bc72b950d3e`
- CI: [46792678925](https://github.com/thewild001/MentorKit/actions/runs/46792678925) — success
- PR: not created
- Merge: not authorized
- Next step: Phase 5 — evidence and feedback, under a separate ODD task.
