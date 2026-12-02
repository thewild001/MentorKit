"""Cooperative execution lifecycle layered on the Phase 3 authorization boundary.

Timeout and cancellation are cooperative: arbitrary Python adapter code cannot
be safely preempted. Adapters must inspect the supplied execution context.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import hmac
import json
import math
import secrets
import threading
import time
from typing import Mapping, Protocol

from .execution import (
    AuthorizationDecision, ExecutionFailure, ExecutionFailureCode,
    ExecutionResult, ExecutionScope, ExecutionStatus, ExecutionStepResult,
    HMACAuthorizationVerifier,
)
from .resolution import ResolutionPlan, ResolvedCapability, compute_plan_digest
from .models import validate_capability_output


class LifecycleState(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    RETRY_WAIT = "RETRY_WAIT"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    TIMED_OUT = "TIMED_OUT"


_TERMINAL = {LifecycleState.SUCCEEDED, LifecycleState.FAILED,
             LifecycleState.CANCELLED, LifecycleState.TIMED_OUT}
_TRANSITIONS = {
    LifecycleState.PENDING: {LifecycleState.RUNNING, LifecycleState.FAILED,
                             LifecycleState.CANCELLED, LifecycleState.TIMED_OUT},
    LifecycleState.RUNNING: {LifecycleState.RETRY_WAIT, LifecycleState.SUCCEEDED,
                             LifecycleState.FAILED, LifecycleState.CANCELLED,
                             LifecycleState.TIMED_OUT},
    LifecycleState.RETRY_WAIT: {LifecycleState.RUNNING, LifecycleState.FAILED,
                                LifecycleState.CANCELLED, LifecycleState.TIMED_OUT},
}


class LifecycleFailureCode(str, Enum):
    INVALID_PLAN = "INVALID_PLAN"
    INVALID_TIMEOUT = "INVALID_TIMEOUT"
    INVALID_RETRY_POLICY = "INVALID_RETRY_POLICY"
    AUTHORIZATION_MISSING = "AUTHORIZATION_MISSING"
    AUTHORIZATION_INVALID = "AUTHORIZATION_INVALID"
    AUTHORIZATION_DENIED = "AUTHORIZATION_DENIED"
    AUTHORIZATION_EXPIRED = "AUTHORIZATION_EXPIRED"
    AUTHORIZATION_NOT_YET_VALID = "AUTHORIZATION_NOT_YET_VALID"
    AUTHORIZATION_REPLAYED = "AUTHORIZATION_REPLAYED"
    ADAPTER_MISSING = "ADAPTER_MISSING"
    ADAPTER_ERROR = "ADAPTER_ERROR"
    CANCELLED = "CANCELLED"
    TIMED_OUT = "TIMED_OUT"


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    max_attempts: int = 1
    backoff_seconds: float = 0.0

    def validate(self) -> None:
        if isinstance(self.max_attempts, bool) or not isinstance(self.max_attempts, int) or not 1 <= self.max_attempts <= 5:
            raise ValueError("max_attempts must be an integer between 1 and 5")
        if (isinstance(self.backoff_seconds, bool)
                or not isinstance(self.backoff_seconds, (int, float))
                or not math.isfinite(self.backoff_seconds)
                or not 0 <= self.backoff_seconds <= 30):
            raise ValueError("backoff_seconds must be finite and between 0 and 30")


class CancellationToken:
    """Thread-safe cooperative cancellation signal."""

    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def wait(self, timeout: float) -> bool:
        return self._event.wait(timeout)


class LifecycleAbort(Exception):
    def __init__(self, state: LifecycleState):
        self.state = state


@dataclass(frozen=True, slots=True)
class ExecutionContext:
    deadline_monotonic: float
    cancellation: CancellationToken
    attempt: int
    idempotency_key: str

    def check(self) -> None:
        if self.cancellation.cancelled:
            raise LifecycleAbort(LifecycleState.CANCELLED)
        if time.monotonic() >= self.deadline_monotonic:
            raise LifecycleAbort(LifecycleState.TIMED_OUT)

    def remaining_seconds(self) -> float:
        self.check()
        return max(0.0, self.deadline_monotonic - time.monotonic())


@dataclass(frozen=True, slots=True)
class LifecycleAdapterOutcome:
    success: bool
    summary: str
    retryable: bool = False
    output: Mapping[str, object] | None = None


class LifecycleAdapter(Protocol):
    supports_idempotency: bool

    def invoke(
        self, entrypoint_key: str, inputs: Mapping[str, object],
        context: ExecutionContext,
    ) -> LifecycleAdapterOutcome:
        ...


@dataclass(frozen=True, slots=True)
class LifecycleEvent:
    state: LifecycleState
    event_type: str
    capability_id: str | None
    attempt: int
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class LifecycleExecutionResult:
    plan_id: str
    execution_id: str
    state: LifecycleState
    steps: tuple[ExecutionStepResult, ...]
    events: tuple[LifecycleEvent, ...]
    failure: ExecutionFailure | None = None

    @property
    def success(self) -> bool:
        return self.state is LifecycleState.SUCCEEDED and self.failure is None


class _StateMachine:
    def __init__(self, started: float):
        self.state = LifecycleState.PENDING
        self.started = started
        self.events: list[LifecycleEvent] = [
            LifecycleEvent(self.state, "created", None, 0, 0.0)
        ]

    def record(self, event_type: str, capability_id: str | None,
               attempt: int, now: float) -> None:
        self.events.append(LifecycleEvent(
            self.state, event_type, capability_id, attempt,
            max(0.0, now - self.started),
        ))

    def transition(self, state: LifecycleState, event_type: str,
                   capability_id: str | None, attempt: int, now: float) -> None:
        if self.state in _TERMINAL or state not in _TRANSITIONS.get(self.state, set()):
            raise ValueError(f"invalid lifecycle transition: {self.state.value} -> {state.value}")
        self.state = state
        self.record(event_type, capability_id, attempt, now)


def _thaw(value: object) -> object:
    if isinstance(value, tuple):
        if all(isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], str) for item in value):
            return {key: _thaw(item) for key, item in value}
        return [_thaw(item) for item in value]
    return value


def _failure_from_execution(failure: ExecutionFailure | None) -> LifecycleFailureCode:
    if failure is None:
        return LifecycleFailureCode.ADAPTER_ERROR
    mapping = {
        ExecutionFailureCode.AUTHORIZATION_MISSING: LifecycleFailureCode.AUTHORIZATION_MISSING,
        ExecutionFailureCode.AUTHORIZATION_INVALID: LifecycleFailureCode.AUTHORIZATION_INVALID,
        ExecutionFailureCode.AUTHORIZATION_DENIED: LifecycleFailureCode.AUTHORIZATION_DENIED,
        ExecutionFailureCode.AUTHORIZATION_EXPIRED: LifecycleFailureCode.AUTHORIZATION_EXPIRED,
        ExecutionFailureCode.AUTHORIZATION_NOT_YET_VALID: LifecycleFailureCode.AUTHORIZATION_NOT_YET_VALID,
        ExecutionFailureCode.AUTHORIZATION_REPLAYED: LifecycleFailureCode.AUTHORIZATION_REPLAYED,
        ExecutionFailureCode.ADAPTER_MISSING: LifecycleFailureCode.ADAPTER_MISSING,
        ExecutionFailureCode.INVALID_PLAN: LifecycleFailureCode.INVALID_PLAN,
    }
    return mapping.get(failure.code, LifecycleFailureCode.ADAPTER_ERROR)


class CapabilityLifecycleExecutor:
    """Runs an authorized plan with cooperative deadlines, cancellation and safe retries."""

    def execute(
        self,
        plan: ResolutionPlan,
        authorization: AuthorizationDecision | None,
        *,
        adapters: Mapping[str, LifecycleAdapter],
        verifier: HMACAuthorizationVerifier,
        timeout_seconds: float = 300.0,
        cancellation: CancellationToken | None = None,
        retry_policy: RetryPolicy = RetryPolicy(),
        now: int | None = None,
    ) -> LifecycleExecutionResult:
        started = time.monotonic()
        execution_id = secrets.token_hex(16)
        machine = _StateMachine(started)
        token = cancellation if cancellation is not None else CancellationToken()
        steps: list[ExecutionStepResult] = []

        def finish(state: LifecycleState, code: LifecycleFailureCode,
                   message: str, capability_id: str | None = None,
                   attempt: int = 0) -> LifecycleExecutionResult:
            if machine.state not in _TERMINAL:
                machine.transition(state, state.value.lower(), capability_id, attempt, time.monotonic())
            return LifecycleExecutionResult(
                getattr(plan, "plan_id", ""), execution_id, machine.state, tuple(steps),
                tuple(machine.events), ExecutionFailure(
                    _execution_code(code), message
                ),
            )

        if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
                or not math.isfinite(timeout_seconds) or timeout_seconds <= 0
                or timeout_seconds > 86400):
            return finish(LifecycleState.FAILED, LifecycleFailureCode.INVALID_TIMEOUT,
                          "timeout_seconds must be finite and between 0 and 86400")
        try:
            retry_policy.validate()
        except (AttributeError, TypeError, ValueError):
            return finish(LifecycleState.FAILED, LifecycleFailureCode.INVALID_RETRY_POLICY,
                          "retry policy is invalid")
        if not isinstance(plan, ResolutionPlan):
            return finish(LifecycleState.FAILED, LifecycleFailureCode.INVALID_PLAN,
                          "a resolved capability plan is required")
        try:
            digest = compute_plan_digest(plan)
            if not plan.steps or not hmac.compare_digest(plan.plan_id, digest):
                raise ValueError("invalid plan")
        except (AttributeError, TypeError, ValueError):
            return finish(LifecycleState.FAILED, LifecycleFailureCode.INVALID_PLAN,
                          "resolved plan integrity check failed")
        if not isinstance(adapters, Mapping) or not isinstance(verifier, HMACAuthorizationVerifier):
            return finish(LifecycleState.FAILED, LifecycleFailureCode.ADAPTER_MISSING,
                          "trusted adapters or authorization verifier are unavailable")
        for step in plan.steps:
            adapter = adapters.get(step.entrypoint.adapter)
            if adapter is None or not callable(getattr(adapter, "invoke", None)):
                return finish(LifecycleState.FAILED, LifecycleFailureCode.ADAPTER_MISSING,
                              "a required lifecycle adapter is unavailable", step.capability_id)
        authorization_failure = verifier.verify_and_consume(authorization, plan, now=now)
        if authorization_failure is not None:
            return finish(LifecycleState.FAILED, _failure_from_execution(authorization_failure),
                          authorization_failure.message)

        deadline = started + float(timeout_seconds)
        try:
            if token.cancelled:
                raise LifecycleAbort(LifecycleState.CANCELLED)
            if time.monotonic() >= deadline:
                raise LifecycleAbort(LifecycleState.TIMED_OUT)
            machine.transition(LifecycleState.RUNNING, "execution_started", None, 0, time.monotonic())
            for step in plan.steps:
                adapter = adapters[step.entrypoint.adapter]
                idempotency_key = hashlib.sha256(
                    f"{execution_id}:{plan.plan_id}:{step.capability_id}".encode("utf-8")
                ).hexdigest()
                attempt = 0
                while True:
                    attempt += 1
                    context = ExecutionContext(deadline, token, attempt, idempotency_key)
                    context.check()
                    machine.record("step_attempt_started", step.capability_id, attempt, time.monotonic())
                    try:
                        outcome = adapter.invoke(
                            step.entrypoint.key,
                            {name: _thaw(value) for name, value in step.inputs},
                            context,
                        )
                        context.check()
                        if (not isinstance(outcome, LifecycleAdapterOutcome)
                                or not isinstance(outcome.success, bool)
                                or not isinstance(outcome.retryable, bool)
                                or not isinstance(outcome.summary, str)
                                or not outcome.summary.strip()):
                            raise TypeError("adapter returned an invalid lifecycle outcome")
                    except LifecycleAbort:
                        raise
                    except Exception:
                        outcome = LifecycleAdapterOutcome(False, "adapter invocation failed", False)

                    if outcome.success:
                        try:
                            validate_capability_output(step.outputs, outcome.output)
                        except (TypeError, ValueError):
                            outcome = LifecycleAdapterOutcome(False, "adapter output failed contract validation", False)
                    if outcome.success:
                        steps.append(ExecutionStepResult(
                            step.capability_id, step.entrypoint.adapter, step.entrypoint.key,
                            ExecutionStatus.SUCCESS, "adapter completed", None,
                            hashlib.sha256(json.dumps(outcome.output, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest() if outcome.output is not None else None,
                        ))
                        machine.record("step_succeeded", step.capability_id, attempt, time.monotonic())
                        break

                    retry_allowed = (
                        outcome.retryable and step.idempotent
                        and getattr(adapter, "supports_idempotency", False) is True
                        and attempt < retry_policy.max_attempts
                    )
                    if retry_allowed:
                        machine.transition(LifecycleState.RETRY_WAIT, "retry_scheduled",
                                           step.capability_id, attempt, time.monotonic())
                        if token.wait(float(retry_policy.backoff_seconds)):
                            raise LifecycleAbort(LifecycleState.CANCELLED)
                        if time.monotonic() >= deadline:
                            raise LifecycleAbort(LifecycleState.TIMED_OUT)
                        machine.transition(LifecycleState.RUNNING, "retry_started",
                                           step.capability_id, attempt + 1, time.monotonic())
                        continue

                    steps.append(ExecutionStepResult(
                        step.capability_id, step.entrypoint.adapter, step.entrypoint.key,
                        ExecutionStatus.FAILED, "adapter invocation failed",
                    ))
                    state = LifecycleState.FAILED
                    machine.transition(LifecycleState.FAILED, "step_failed",
                                       step.capability_id, attempt, time.monotonic())
                    return LifecycleExecutionResult(
                        plan.plan_id, execution_id, state, tuple(steps), tuple(machine.events),
                        ExecutionFailure(_execution_code(LifecycleFailureCode.ADAPTER_ERROR),
                                         "adapter invocation failed; sensitive details were suppressed"),
                    )

            machine.transition(LifecycleState.SUCCEEDED, "execution_succeeded", None, 0, time.monotonic())
            return LifecycleExecutionResult(plan.plan_id, execution_id, machine.state, tuple(steps),
                                            tuple(machine.events), None)
        except LifecycleAbort as abort:
            code = (LifecycleFailureCode.CANCELLED if abort.state is LifecycleState.CANCELLED
                    else LifecycleFailureCode.TIMED_OUT)
            if steps:
                steps.append(ExecutionStepResult(
                    plan.steps[len(steps)].capability_id,
                    plan.steps[len(steps)].entrypoint.adapter,
                    plan.steps[len(steps)].entrypoint.key,
                    ExecutionStatus.FAILED,
                    "step did not complete before cancellation or deadline",
                ))
            return finish(abort.state, code,
                          "execution cancelled cooperatively" if code is LifecycleFailureCode.CANCELLED
                          else "execution deadline exceeded")


def _execution_code(code: LifecycleFailureCode) -> ExecutionFailureCode:
    mapping = {
        LifecycleFailureCode.INVALID_PLAN: ExecutionFailureCode.INVALID_PLAN,
        LifecycleFailureCode.AUTHORIZATION_MISSING: ExecutionFailureCode.AUTHORIZATION_MISSING,
        LifecycleFailureCode.AUTHORIZATION_INVALID: ExecutionFailureCode.AUTHORIZATION_INVALID,
        LifecycleFailureCode.AUTHORIZATION_DENIED: ExecutionFailureCode.AUTHORIZATION_DENIED,
        LifecycleFailureCode.AUTHORIZATION_EXPIRED: ExecutionFailureCode.AUTHORIZATION_EXPIRED,
        LifecycleFailureCode.AUTHORIZATION_NOT_YET_VALID: ExecutionFailureCode.AUTHORIZATION_NOT_YET_VALID,
        LifecycleFailureCode.AUTHORIZATION_REPLAYED: ExecutionFailureCode.AUTHORIZATION_REPLAYED,
        LifecycleFailureCode.ADAPTER_MISSING: ExecutionFailureCode.ADAPTER_MISSING,
        LifecycleFailureCode.ADAPTER_ERROR: ExecutionFailureCode.ADAPTER_ERROR,
        LifecycleFailureCode.CANCELLED: ExecutionFailureCode.CANCELLED,
        LifecycleFailureCode.TIMED_OUT: ExecutionFailureCode.TIMED_OUT,
        LifecycleFailureCode.INVALID_TIMEOUT: ExecutionFailureCode.INVALID_TIMEOUT,
        LifecycleFailureCode.INVALID_RETRY_POLICY: ExecutionFailureCode.INVALID_RETRY_POLICY,
    }
    return mapping[code]
