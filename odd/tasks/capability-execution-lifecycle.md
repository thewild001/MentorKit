# Capability Execution Lifecycle

- Status: active
- Phase: 4 — Execution lifecycle
- Branch: `feat/capability-system-contract`
- Parent work: `odd/tasks/capability-execution-interface.md`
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
5. **Stable idempotency key.** Every invocation attempt for the same capability in the same plan receives the same opaque key derived from the canonical plan digest and capability identity. The adapter is responsible for enforcing it at the external effect boundary. This key is not authorization and does not grant permission.
6. **Authorization remains one-shot.** Phase 3 authorization is validated and consumed once before the lifecycle begins. Retry attempts occur only inside that single authorized execution and exact plan scope; no new authorization is inferred or minted.
7. **No false guarantees.** The lifecycle records requested cancellation and terminal outcomes. It does not claim rollback, exactly-once effects, or hard cancellation. A timeout/cancel racing with an adapter's irreversible effect is reported honestly.
8. **Deterministic observability.** Immutable transition history records state, step identity, attempt number, and monotonic elapsed offset; it excludes input values, credentials, adapter exception text, and raw idempotency keys.

## Acceptance criteria

- S1: Invalid state transitions and transitions from terminal states are rejected.
- S2: The plan has one validated monotonic deadline; cancellation is observable before and after every adapter call.
- S3: A timeout/cancellation prevents subsequent steps and produces the correct terminal result.
- S4: Retry policy is bounded and defaults to no retries; only explicitly idempotent capabilities and idempotency-aware adapters can retry retryable failures.
- S5: A stable per-plan/per-capability idempotency key is passed to all attempts; it is never exposed in results/logging.
- S6: Authorization remains plan-scoped and is consumed once; no retry path bypasses it or consumes another decision.
- S7: Structured immutable lifecycle events/results preserve partial execution and never echo sensitive inputs or adapter exceptions.
- S8: No hard-preemption, rollback, exactly-once, or durable cross-process guarantees are claimed.
- S9: Unit tests cover valid/invalid transitions, timeout, cancellation, retry boundaries, idempotency, partial failures, authorization and redaction.
- S10: Update capability contract, package guide, root README and this ODD task; close only with full CI evidence.

## Tasks

- [x] T1 — Inspect Phase 3 execution boundary, plan digest, and test conventions.
- [ ] T2 — Add idempotency declaration to capability descriptors and resolved plan digest.
- [ ] T3 — Define lifecycle state machine, cancellation token, execution context, and immutable events.
- [ ] T4 — Implement shared deadline, cooperative timeout/cancellation, and bounded retry policy.
- [ ] T5 — Bind stable idempotency keys to plan/capability and enforce retry eligibility.
- [ ] T6 — Add lifecycle, concurrency, authorization, partial-execution, and redaction tests.
- [ ] T7 — Update package exports, capability contract, package guide, and root README.
- [ ] T8 — Run full cross-platform CI, record evidence, and close ODD task.

## Verification

- [ ] S1-S10: pending implementation and CI.
- [ ] Tests/checks: pending.
- [ ] Regressions: pending.

## Log

L1. User authorized Phase 4 after Phase 3 was completed on the isolated capability-system branch.
L2. Phase 3 uses process-local authorization replay protection; Phase 4 does not claim to make it durable.
L3. Timeout and cancellation are deliberately cooperative. Hard termination of arbitrary Python adapter code is not safe or guaranteed.
L4. Retries are not equivalent to exactly-once execution. They require explicit idempotency declaration and adapter-side enforcement using a stable key.
L5. ODD remains the authority for scope and authorization; lifecycle controls execution only after the Phase 3 authorization verifier succeeds.

## Delivery

- Status: active
- Branch: `feat/capability-system-contract`
- PR: not created
- Merge: not authorized
- Next step: implement T2-T7, verify on all supported CI platforms, and close this task.
