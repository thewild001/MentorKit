# capability-execution-interface

## Objective

Implement Phase 3 of ` .mentorkit/capabilities/runtime/CONTRACT.md`: define a runtime-neutral execution interface that can invoke only a resolved plan covered by an authentic, explicit, unexpired, one-time authorization decision. Keep runtime integration out of scope and provide a deterministic recording adapter for tests.

ODD remains the sole authority for scope and authorization. A resolved plan is not permission to execute. The execution layer must fail closed before invoking any adapter.

## Classification and boundaries

- Classification: SUBSTANTIAL — introduces a security-sensitive execution boundary across capability contracts, authorization, adapter invocation, and tests.
- In scope: immutable authorization/scope/result models, plan integrity binding, trusted HMAC authorization boundary, one-time decision consumption, adapter protocol, deterministic recording adapter, sequential plan execution, structured failures, tests, documentation.
- Out of scope: real agent/runtime adapters, shell/process execution, network access, credential loading, installation, persistent authorization/replay stores, retries, timeout/cancellation, parallel execution, lifecycle orchestration, result-validation policies, feedback learning, runtime bootstrap integration.

## Specs

S1. Execution is bound to the exact resolved plan.
- Acceptance: recompute and verify the plan digest from every execution-relevant field before authorization is accepted; reject malformed, altered, or internally inconsistent plans.
- Checks: altered plan ID, altered step, altered input, altered permissions/effects, and malformed plan tests.

S2. Authorization is explicit, trusted, scoped, and verifiable.
- Acceptance: no boolean flag or caller-constructed decision is sufficient; decisions are authenticated with HMAC-SHA256 by an explicitly injected authority/verifier trust boundary; decision binds principal, plan digest, exact ordered capability/entrypoint/permission/effect scopes, policy version, issue/expiry times, unique decision ID, and nonce.
- Checks: missing decision, invalid signature, denied decision, wrong plan, wrong scope, expired/future decision, malformed metadata, and tampered decision tests.
- Security note: the signing authority is available only to the trusted ODD/policy integration; this phase does not infer approval from discovery, selection, resolution, or user-provided booleans.

S3. Authorization is one-time and fail-closed.
- Acceptance: verifier atomically consumes a valid decision ID/nonce before any adapter invocation; replay attempts fail; every preflight failure results in zero adapter calls.
- Checks: replay and no-invocation assertions for all authorization/preflight failures.
- Limitation: replay tracking is process-local in this phase; a future persistent store is required for multi-process or restart-safe replay prevention.

S4. Adapter invocation uses a narrow, runtime-neutral interface.
- Acceptance: adapters receive only a resolved adapter-owned entrypoint reference and normalized inputs; no shell, filesystem path, URL, callable descriptor, credential, or runtime-specific command is accepted as an entrypoint.
- Checks: recording adapter contract tests and unknown/missing adapter failures.

S5. Results and failures are structured and do not leak input values.
- Acceptance: execution returns immutable per-step outcomes and an aggregate status; adapter exceptions become typed failures with safe messages; no input values, credentials, or secret-bearing exception text are copied into result diagnostics.
- Checks: success, adapter failure, missing adapter, partial execution, immutable result, and redaction tests.

S6. Phase 3 does not add real external side effects or runtime integration.
- Acceptance: only the deterministic recording adapter is supplied; no shell/process/network execution, runtime bootstrap changes, or credentials are introduced.
- Checks: full regression suite, API boundary tests, and repository CI.

S7. ODD and project documentation accurately describe the new boundary.
- Acceptance: update capability contract, package guide, and root README; preserve the phase history/consolidation record; close this task only with CI evidence.
- Checks: documentation links/status and cross-platform CI.

## Design constraints

- Python standard library only.
- Keep authorization types and execution contracts in a dedicated ` .mentorkit/capabilities/runtime/execution.py`; export only intentional public APIs.
- Plan digest canonicalization must be shared with resolution, not duplicated with divergent serialization.
- HMAC key material must be injected into the trusted authority/verifier and never serialized, returned, or logged.
- The authority is a trust boundary, not an automatic policy engine. ODD/policy code must decide whether approval is warranted before calling it.
- Decision scope must exactly match the plan's ordered steps, entrypoints, permissions, and effects.
- Consume a valid authorization once before the first adapter invocation; never retry a consumed decision automatically.
- Validate all required adapter registrations before consuming authorization or invoking any adapter.
- Execute dependencies in the plan's existing order. A failure stops subsequent steps and reports completed prior steps as partial execution; no rollback is implied.
- Recording adapter must not perform external effects and must not retain or echo input values.
- Avoid logging or returning raw adapter exception messages because they may contain secrets.
- Keep the package independent of the six agent runtimes and the canonical skills registry.

## Tasks

- [x] T1 — Inspect post-squash branch, resolution-plan model, ODD authorization contract, and test conventions
  - Spec: S1-S7
  - Route: ` .mentorkit/capabilities/runtime/resolution.py`, ` .mentorkit/capabilities/runtime/__init__.py`, `.mentorkit/odd/CONTRACT.md`, `tests/`
- [x] T2 — Add canonical plan digest and integrity validation
  - Commit: b7125bd8881a08ac6fdd50ef1041b86408f2d8fe
  - Spec: S1
  - Route: ` .mentorkit/capabilities/runtime/resolution.py`, tests
- [x] T3 — Define immutable authorization scopes/decisions and trusted HMAC authority/verifier
  - Commit: c91e1ba69f5d4fb0d2d0e70ddf0eba4d19da74b4
  - Spec: S2-S3
  - Route: ` .mentorkit/capabilities/runtime/execution.py`, tests
- [x] T4 — Define adapter protocol, deterministic recording adapter, executor, structured results/errors
  - Commit: c91e1ba69f5d4fb0d2d0e70ddf0eba4d19da74b4; 8f26553462782bd1ef82cc5aa2ea5bcb4211465d
  - Spec: S4-S5
  - Route: ` .mentorkit/capabilities/runtime/execution.py`, tests
- [x] T5 — Add security, replay, tampering, failure, redaction, and no-invocation tests
  - Commits: 0f3c974fcd3e617da20ba08aa74e31b732f53efc; d14704b48d69d32517fa081aa268d38869362386; df91f4b283682a166436b5e742ec2d41989b133e
  - Spec: S1-S6
  - Route: `tests/test_capability_execution.py`
- [x] T6 — Update package exports, capability contract, package README, and root README
  - Commits: b7125bd8881a08ac6fdd50ef1041b86408f2d8fe; 8f26553462782bd1ef82cc5aa2ea5bcb4211465d
  - Spec: S2-S7
  - Route: ` .mentorkit/capabilities/runtime/__init__.py`, ` .mentorkit/capabilities/runtime/CONTRACT.md`, ` .mentorkit/capabilities/runtime/README.md`, `README.md`
- [x] T7 — Run full repository CI, record evidence, and close this ODD task
  - Spec: S1-S7
  - Route: verification and this task
  - Commit: adbe1f9b33f433a598a1304a244a65a3cdb0d39b

## Verification

- [x] S1 — canonical plan digest covers snapshot, root identity/version/fingerprint, resolver version, ordered steps, entrypoints, normalized inputs, dependencies, permissions, and effects; malformed/altered plans fail closed
- [x] S2 — HMAC-SHA256 decisions bind principal, plan digest, exact ordered scopes, policy/approval metadata, issue/expiry, decision ID, and nonce; invalid signatures, denied decisions, wrong plans/scopes, expired/future decisions, and malformed metadata are rejected
- [x] S3 — valid decisions are consumed atomically once per process before invocation; replay is rejected; adapter preflight failures do not consume the decision or invoke adapters
- [x] S4 — runtime-neutral adapter protocol receives adapter-owned keys and normalized inputs; no shell/process/network/path entrypoint support or runtime integration was added
- [x] S5 — immutable per-step/aggregate results cover success, failure, and partial execution; adapter exceptions are suppressed and input values are not retained or echoed by the recording adapter
- [x] S6 — recording adapter is deterministic and side-effect-free; no credentials, external adapters, bootstrap wiring, or runtime dependencies were introduced
- [x] S7 — capability contract, package guide, root README, public exports, and ODD task updated
- [x] Tests/checks: GitHub Actions Platform Smoke Test run [46790570315](https://github.com/thewild001/MentorKit/actions/runs/46790570315) — 85 tests passed, 1 intentionally skipped; Ubuntu, macOS, and Windows smoke jobs passed
- [x] Regressions: PRD extractor, skills registry, ODD/planning/knowledge contracts, all six agent context-selection jobs, and Windows selective installation passed

## Log

L1. User authorized Phase 3 after requesting that the Phase 0–2 branch history be consolidated by squash.
L2. Branch history was consolidated into one commit while preserving the complete tree and the Phase 0, Phase 1, and Phase 2 ODD records. See `.mentorkit/odd/tasks/capability-system-history-consolidation.md`.
L3. The post-squash branch remains isolated from `main`; no PR or merge was created.
L4. Phase 3 implementation must not connect real agent runtimes or infer authorization from a resolved plan.
L5. Implemented a canonical plan digest shared with resolution; HMAC-signed authorization decisions are bound to the exact plan and ordered execution scope. The verifier checks signature, decision, validity window, and replay state before any adapter invocation.
L6. The executor preflights all adapter registrations before consuming authorization, invokes dependencies in resolved order, stops after the first failure, and returns immutable structured results. Adapter exception text is suppressed; the recording adapter stores only entrypoint keys and input names.
L7. Initial CI runs exposed two test-fixture issues (same-plan comparison and a malformed fixture line). Both were corrected; the final run 46790570315 passed 85 tests (1 intentionally skipped) and all cross-platform/runtime-selection jobs.
L8. Package exports, capability contract, package guide, and root README now describe Phase 3 accurately. Real runtime adapters and the execution lifecycle remain explicitly out of scope.
L9. Replay protection is process-local; durable cross-process/restart-safe replay storage is a documented prerequisite for production multi-worker use.
L10. Closed this ODD work unit in commit `adbe1f9b33f433a598a1304a244a65a3cdb0d39b` after final CI evidence.

## Delivery

- Status: complete
- Branch: `feat/capability-system-contract`
- PR: not created
- Merge: not authorized
- Next step: Phase 4 — execution lifecycle (timeouts, cancellation, retries, idempotency, and explicit state transitions), under a separate ODD task.
