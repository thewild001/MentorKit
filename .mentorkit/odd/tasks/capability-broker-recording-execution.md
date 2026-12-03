# Broker-to-Executor Integration — Recording Adapter Only

## Status

**Status: active — automated verification passed; operator-run terminal validation remains pending. No external execution adapters or runtime execution are in scope.**

## Objective

Integrate the trusted foreground `CapabilityApprovalBroker` with the existing host-side `CapabilityExecutor` so an approval grant can be consumed in the same broker process that issued it. The first vertical slice must use only the built-in `RecordingExecutionAdapter`, which records invocation metadata and performs no external effects.

The goal is to prove the complete control flow:

`fresh discovery → fresh resolution → human approval → ODD event → one-shot durable claim → executor → recording result`.

This task does not enable arbitrary capability execution, external side effects, or an agent-callable execution interface.

## Context and constraints

- Phase 8 implements approval and issues a short-lived HMAC decision, but the current CLI closes the broker immediately after approval. Consequently, the in-memory grant is intentionally discarded and cannot be consumed by a later process.
- `CapabilityExecutor` already performs plan-digest and scope verification, adapter preflight, one-shot authorization consumption, and safe result normalization.
- `DurableHMACAuthorizationVerifier` must remain the verifier used by the broker; do not substitute the process-local verifier.
- `RecordingExecutionAdapter` records entrypoint and input field names only. It must remain the only adapter enabled by this task.
- OpenCode MCP and all agent-facing runtime surfaces remain read-only. No `execute` or `authorize` tool may be added.
- No caller-provided adapter mapping, callable, factory, module path, shell command, or dynamic import may cross the broker boundary.
- No retries, lifecycle scheduling, background process, daemon, IPC, network listener, or persistent signing key are introduced.
- Same-user shell/PTY compromise remains an explicit non-goal; this task does not strengthen the Phase 8 OS identity boundary.

## Scope

### S1 — Broker-owned recording execution

- Add one explicit broker operation that performs approval and, only after approval, invokes `CapabilityExecutor` using a broker-owned `RecordingExecutionAdapter`.
- The broker must reject plans containing any adapter namespace other than the exact recording adapter namespace supported by the implementation.
- The adapter instance and mapping must be created/owned internally; callers cannot inject executable objects.
- The method must consume the exact authorization returned by the current approval operation with the existing durable verifier before any adapter invocation.
- Denial, approval-surface failure, expired grants, invalid plans, missing/unsupported adapter references, or durable claim-store failure must produce no adapter invocation.
- Return a structured result that distinguishes approval denial, execution failure, and successful recording. Do not imply that a recorded invocation performed the declared external effect.

### S2 — One-shot and plan-bound behavior

- Preserve the existing exact plan digest and ordered scope checks.
- The authorization must be consumed once through SQLite before the recording adapter is called.
- A second attempt to consume the same decision must be rejected as replay.
- A changed plan or changed scope must never be executable with the original grant.
- The approval event must exist before execution begins and retain the exact approved plan digest and scope.

### S3 — CLI behavior

- Keep the existing `python -m capabilities.approve` command approval-only and preserve its explicit `Execution: DISABLED` output.
- Do not add a CLI switch that lets an agent or request file activate execution.
- The new broker operation is a trusted-host API for controlled integration tests and future separately reviewed host workflows; it is not exposed through MCP or the default CLI.

### S4 — Tests

Add focused tests proving:
- approved recording plan invokes the recording adapter exactly once;
- denied approval never invokes it;
- unsupported adapter namespace fails closed before approval/execution;
- malformed or altered plan cannot execute;
- durable replay claims are committed before invocation and duplicate consumption is rejected;
- broker restart invalidates outstanding authorization as before;
- MCP import/process boundary remains free of broker, signer, verifier, replay, and executor imports;
- recording results and summaries do not expose raw input values.

### S5 — Documentation and verification

- Update ` .mentorkit/capabilities/runtime/CONTRACT.md`, ` .mentorkit/capabilities/runtime/README.md`, and root `README.md` to distinguish the new recording-only host integration from real execution.
- State explicitly that no real adapter, external effect, or agent-facing execution path is enabled.
- Update this ODD task with implementation decisions, tests, CI evidence, and commit SHA.
- Run focused unit tests and the complete applicable test suite; run cross-platform CI on Ubuntu, macOS, and Windows.
- Review the complete diff and verify that MCP remains read-only.

## Design decisions

1. Use `CapabilityExecutor` for the first vertical slice; do not add lifecycle retries, cancellation, timeout orchestration, or evidence persistence to this integration.
2. Keep the broker as the only owner of the ephemeral signing authority, durable verifier, and recording adapter instance.
3. Do not accept adapters as method parameters. The implementation itself constructs the sole permitted recording adapter.
4. Preserve the existing approval-only CLI. This phase proves the in-process handoff without creating a new user-facing execution command.
5. Treat `RecordingExecutionAdapter` as a verification instrument, not as a production adapter or a simulation of external side-effect safety.

## Tasks

- [x] T1 — Inspected executor, broker, durable replay verifier, MCP import boundary, and current tests; confirmed the host-only handoff can reuse existing plan verification.
- [x] T2 — Added `CapabilityApprovalBroker.approve_and_record()` and `BrokerRecordingExecutionResult`; the broker owns the sole recording adapter.
- [x] T3 — Added focused tests for approved invocation, denial, unsupported adapter rejection before prompting, one-shot replay rejection, and raw-input redaction. Existing executor tests cover altered/invalid plan rejection.
- [x] T4 — Updated the capability contract, capability guide, root README, and this ODD task.
- [x] T5a — Focused and full automated suite passed on Ubuntu, macOS, and Windows; the latest verified run executed 179 tests per platform (one sample-dependent skip).
- [x] T5b — Reviewed broker/executor ordering, durable claims, ODD event persistence, failure handling, input redaction, and MCP read-only import/process boundary. Integration tests exercise the real `CLIApprovalSurface` with TTY-like streams for exact-challenge approval, explicit denial, and expiry-before-prompt; denial and expiry assert zero recording invocations.
- [ ] T5c — Operator must run the documented procedure in an independently opened real terminal, confirming approval and denial/expiry behavior.

## Verification log

Implementation evidence: commits `f5fa201` (broker integration), `554565a` (focused tests), `aa72a94` (broker boundary documentation), `a44bf17` / `1832350` / `c380039` (contract and README updates). The baseline cross-platform run `46931819762` on commit `b0c57ac` passed all 10 jobs; the Ubuntu, macOS, and Windows jobs each ran the then-current suite: 176 tests, 1 sample-dependent skip, no failures. The expanded suite now exercises the real `CLIApprovalSurface` through TTY-like streams for approval, denial, and expiry. Approval verifies the rendered Security Gate, successful recording result, and durable claim; denial verifies the rendered challenge is rejected and no invocation occurs; expiry verifies the real surface rejects the expired request before rendering and no invocation occurs. These are automated terminal-surface tests, not a human-operated terminal check. An intermediate run `46933508547` exposed a test-harness newline escaping error; it was corrected in commit `7005949`. The follow-up run `46933527603` passed all 10 jobs, with 177 tests, 1 sample-dependent skip, and no failures on Ubuntu, macOS, and Windows. The final expanded-suite run `46967201451` (#458) on commit `e96e037141dbee6e2972b060db3630d36d0905c8` passed all 10 jobs. Ubuntu, macOS, and Windows each ran 179 tests with one sample-dependent skip and no failures. The three real-CLI-surface tests for approval, denial, and expiry all passed. The skip is `test_sample`, because no sample PRD was supplied.

Static security review: `approve_and_record` fixes the required adapter namespace to `recording` before prompting and accepts no adapter object or mapping from the caller. The broker constructs the adapter internally. `CapabilityExecutor` preflights adapters, verifies the exact plan and scope, consumes the authorization through `DurableHMACAuthorizationVerifier`, and only then invokes the adapter. The durable verifier commits the SQLite claim before returning success; claim-store errors fail closed. The ODD approval event is appended before a grant is issued. Adapter exceptions are normalized to a generic failure without exposing exception text. MCP remains read-only: its advertised tools are discover/select/resolve, and the import-boundary test confirms the read-only runtime does not load execution authority. No real adapter or external effect is enabled.

Known limitation retained: a same-user process with unrestricted shell access can create/control a pseudo-terminal; `isatty()` is not proof of human identity. The automated terminal integration test uses a TTY-like stream and does not replace the operator-run check in an independently opened real terminal. Follow ` .mentorkit/capabilities/runtime/SECURITY_GATE_MANUAL_TEST.md` for that final validation.

## Delivery

- Branch: `feat/security-gate-premium-cli`
- Review candidate: pending
- Verification: final expanded-suite run #458 passed: 179 tests per OS (one sample-dependent skip); real-terminal operator check pending
- Real adapters: not in scope
- MCP execution: disabled
- Merge/PR: not authorized by this task
