"""Explicit, plan-scoped authorization and runtime-neutral capability execution.

No runtime adapter is provided here. The recording adapter is deliberately
side-effect-free and exists for contract tests and local integration checks.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import hmac
import json
import secrets
import threading
import time
from typing import Mapping, Protocol

from .resolution import ResolutionPlan, ResolvedCapability, compute_plan_digest


class ExecutionStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    PARTIAL = "PARTIAL"


class ExecutionFailureCode(str, Enum):
    INVALID_PLAN = "INVALID_PLAN"
    AUTHORIZATION_MISSING = "AUTHORIZATION_MISSING"
    AUTHORIZATION_INVALID = "AUTHORIZATION_INVALID"
    AUTHORIZATION_DENIED = "AUTHORIZATION_DENIED"
    AUTHORIZATION_EXPIRED = "AUTHORIZATION_EXPIRED"
    AUTHORIZATION_NOT_YET_VALID = "AUTHORIZATION_NOT_YET_VALID"
    AUTHORIZATION_REPLAYED = "AUTHORIZATION_REPLAYED"
    ADAPTER_MISSING = "ADAPTER_MISSING"
    ADAPTER_ERROR = "ADAPTER_ERROR"
    ADAPTER_RESULT_INVALID = "ADAPTER_RESULT_INVALID"
    CANCELLED = "CANCELLED"
    TIMED_OUT = "TIMED_OUT"
    INVALID_TIMEOUT = "INVALID_TIMEOUT"
    INVALID_RETRY_POLICY = "INVALID_RETRY_POLICY"


@dataclass(frozen=True, slots=True)
class ExecutionScope:
    capability_id: str
    adapter: str
    entrypoint_key: str
    permissions: tuple[str, ...]
    effects: tuple[str, ...]

    @classmethod
    def from_step(cls, step: ResolvedCapability) -> "ExecutionScope":
        return cls(
            capability_id=step.capability_id,
            adapter=step.entrypoint.adapter,
            entrypoint_key=step.entrypoint.key,
            permissions=step.permissions,
            effects=step.effects,
        )


@dataclass(frozen=True, slots=True)
class AuthorizationDecision:
    decision_id: str
    principal: str
    decision: str
    plan_digest: str
    scopes: tuple[ExecutionScope, ...]
    policy_version: str
    approval_reference: str
    issued_at: int
    expires_at: int
    nonce: str
    signature: str


@dataclass(frozen=True, slots=True)
class ExecutionFailure:
    code: ExecutionFailureCode
    message: str


@dataclass(frozen=True, slots=True)
class AdapterOutcome:
    """Safe adapter response; adapters must not place secrets in summary."""
    success: bool
    summary: str


@dataclass(frozen=True, slots=True)
class ExecutionStepResult:
    capability_id: str
    adapter: str
    entrypoint_key: str
    status: ExecutionStatus
    summary: str
    failure_code: ExecutionFailureCode | None = None
    output_digest: str | None = None


@dataclass(frozen=True, slots=True)
class ExecutionResult:
    plan_id: str
    status: ExecutionStatus
    steps: tuple[ExecutionStepResult, ...]
    failure: ExecutionFailure | None = None


class ExecutionAdapter(Protocol):
    """Trusted adapter for one adapter namespace."""

    def invoke(self, entrypoint_key: str, inputs: Mapping[str, object]) -> AdapterOutcome:
        ...


def _decision_payload(decision: AuthorizationDecision) -> dict[str, object]:
    return {
        "decision_id": decision.decision_id,
        "principal": decision.principal,
        "decision": decision.decision,
        "plan_digest": decision.plan_digest,
        "scopes": [
            {
                "capability_id": scope.capability_id,
                "adapter": scope.adapter,
                "entrypoint_key": scope.entrypoint_key,
                "permissions": scope.permissions,
                "effects": scope.effects,
            }
            for scope in decision.scopes
        ],
        "policy_version": decision.policy_version,
        "approval_reference": decision.approval_reference,
        "issued_at": decision.issued_at,
        "expires_at": decision.expires_at,
        "nonce": decision.nonce,
    }


def _canonical_bytes(payload: object) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _safe_text(value: object, *, limit: int = 240) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("summary must be a non-empty string")
    return value.strip()[:limit]


class HMACAuthorizationAuthority:
    """Signing authority to be held only by trusted ODD/policy integration.

    Calling issue() is an explicit authorization act. This class does not
    decide policy; callers must obtain approval before invoking it.
    """

    def __init__(self, key: bytes):
        if not isinstance(key, bytes) or len(key) < 32:
            raise ValueError("HMAC key must contain at least 32 bytes")
        self._key = bytes(key)

    def issue(
        self,
        plan: ResolutionPlan,
        *,
        principal: str,
        policy_version: str,
        approval_reference: str,
        decision: str = "allow",
        issued_at: int | None = None,
        ttl_seconds: int = 300,
    ) -> AuthorizationDecision:
        digest = compute_plan_digest(plan)
        if digest != plan.plan_id:
            raise ValueError("cannot authorize an invalid or altered plan")
        for name, value in (
            ("principal", principal), ("policy_version", policy_version),
            ("approval_reference", approval_reference),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if decision not in {"allow", "deny"}:
            raise ValueError("decision must be allow or deny")
        if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or not 1 <= ttl_seconds <= 3600:
            raise ValueError("ttl_seconds must be between 1 and 3600")
        now = int(time.time()) if issued_at is None else issued_at
        if isinstance(now, bool) or not isinstance(now, int) or now < 0:
            raise ValueError("issued_at must be a non-negative integer timestamp")
        unsigned = AuthorizationDecision(
            decision_id=secrets.token_hex(16),
            principal=principal.strip(),
            decision=decision,
            plan_digest=digest,
            scopes=tuple(ExecutionScope.from_step(step) for step in plan.steps),
            policy_version=policy_version.strip(),
            approval_reference=approval_reference.strip(),
            issued_at=now,
            expires_at=now + ttl_seconds,
            nonce=secrets.token_urlsafe(24),
            signature="",
        )
        signature = hmac.new(self._key, _canonical_bytes(_decision_payload(unsigned)), hashlib.sha256).hexdigest()
        return AuthorizationDecision(
            unsigned.decision_id, unsigned.principal, unsigned.decision, unsigned.plan_digest,
            unsigned.scopes, unsigned.policy_version, unsigned.approval_reference,
            unsigned.issued_at, unsigned.expires_at, unsigned.nonce, signature,
        )


class HMACAuthorizationVerifier:
    """Verifies signed decisions and consumes each decision/nonce once per process."""

    def __init__(self, key: bytes):
        if not isinstance(key, bytes) or len(key) < 32:
            raise ValueError("HMAC key must contain at least 32 bytes")
        self._key = bytes(key)
        self._consumed: set[tuple[str, str]] = set()
        self._lock = threading.Lock()

    def verify_and_consume(
        self,
        decision: AuthorizationDecision | None,
        plan: ResolutionPlan,
        *,
        now: int | None = None,
    ) -> ExecutionFailure | None:
        if decision is None:
            return ExecutionFailure(ExecutionFailureCode.AUTHORIZATION_MISSING, "an explicit authorization decision is required")
        if not isinstance(decision, AuthorizationDecision):
            return ExecutionFailure(ExecutionFailureCode.AUTHORIZATION_INVALID, "authorization decision has an invalid type")
        try:
            expected_digest = compute_plan_digest(plan)
            expected_scopes = tuple(ExecutionScope.from_step(step) for step in plan.steps)
            if not hmac.compare_digest(plan.plan_id, expected_digest):
                return ExecutionFailure(ExecutionFailureCode.INVALID_PLAN, "resolved plan integrity check failed")
            if decision.decision != "allow":
                return ExecutionFailure(ExecutionFailureCode.AUTHORIZATION_DENIED, "authorization policy denied execution")
            if not hmac.compare_digest(decision.plan_digest, expected_digest) or decision.scopes != expected_scopes:
                return ExecutionFailure(ExecutionFailureCode.AUTHORIZATION_INVALID, "authorization does not cover this exact plan and scope")
            if not all((decision.decision_id, decision.principal, decision.policy_version,
                        decision.approval_reference, decision.nonce, decision.signature)):
                return ExecutionFailure(ExecutionFailureCode.AUTHORIZATION_INVALID, "authorization metadata is incomplete")
            expected_signature = hmac.new(
                self._key, _canonical_bytes(_decision_payload(decision)), hashlib.sha256
            ).hexdigest()
            if not hmac.compare_digest(decision.signature, expected_signature):
                return ExecutionFailure(ExecutionFailureCode.AUTHORIZATION_INVALID, "authorization signature is invalid")
            current = int(time.time()) if now is None else now
            if isinstance(current, bool) or not isinstance(current, int) or current < 0:
                return ExecutionFailure(ExecutionFailureCode.AUTHORIZATION_INVALID, "execution clock is invalid")
            if decision.issued_at > current:
                return ExecutionFailure(ExecutionFailureCode.AUTHORIZATION_NOT_YET_VALID, "authorization is not yet valid")
            if decision.expires_at <= current or decision.expires_at <= decision.issued_at:
                return ExecutionFailure(ExecutionFailureCode.AUTHORIZATION_EXPIRED, "authorization has expired")
            identity = (decision.decision_id, decision.nonce)
            with self._lock:
                if identity in self._consumed:
                    return ExecutionFailure(ExecutionFailureCode.AUTHORIZATION_REPLAYED, "authorization decision has already been consumed")
                self._consumed.add(identity)
            return None
        except (AttributeError, TypeError, ValueError):
            return ExecutionFailure(ExecutionFailureCode.AUTHORIZATION_INVALID, "authorization decision or plan is malformed")


class RecordingExecutionAdapter:
    """Deterministic adapter for tests; records names only and performs no effects."""

    def __init__(self):
        self.invocations: list[tuple[str, tuple[str, ...]]] = []

    def invoke(self, entrypoint_key: str, inputs: Mapping[str, object]) -> AdapterOutcome:
        if not isinstance(entrypoint_key, str) or not isinstance(inputs, Mapping):
            raise ValueError("invalid adapter invocation")
        names = tuple(sorted(str(name) for name in inputs))
        self.invocations.append((entrypoint_key, names))
        return AdapterOutcome(True, "invocation recorded; no external effects performed")


def _thaw(value: object) -> object:
    if isinstance(value, tuple):
        if all(isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], str) for item in value):
            return {key: _thaw(item) for key, item in value}
        return [_thaw(item) for item in value]
    return value


class CapabilityExecutor:
    """Executes a resolved plan only after preflight and one-time authorization."""

    def execute(
        self,
        plan: ResolutionPlan,
        authorization: AuthorizationDecision | None,
        *,
        adapters: Mapping[str, ExecutionAdapter],
        verifier: HMACAuthorizationVerifier,
        now: int | None = None,
    ) -> ExecutionResult:
        if not isinstance(plan, ResolutionPlan):
            return ExecutionResult("", ExecutionStatus.FAILED, (), ExecutionFailure(
                ExecutionFailureCode.INVALID_PLAN, "a resolved capability plan is required"
            ))
        try:
            digest = compute_plan_digest(plan)
            if not plan.steps or not hmac.compare_digest(plan.plan_id, digest):
                raise ValueError("invalid plan digest or empty plan")
        except (AttributeError, TypeError, ValueError):
            return ExecutionResult(getattr(plan, "plan_id", ""), ExecutionStatus.FAILED, (), ExecutionFailure(
                ExecutionFailureCode.INVALID_PLAN, "resolved plan integrity check failed"
            ))
        if not isinstance(adapters, Mapping) or not isinstance(verifier, HMACAuthorizationVerifier):
            return ExecutionResult(plan.plan_id, ExecutionStatus.FAILED, (), ExecutionFailure(
                ExecutionFailureCode.ADAPTER_MISSING, "trusted adapter registry or authorization verifier is unavailable"
            ))
        # Preflight every adapter before consuming authorization or invoking anything.
        for step in plan.steps:
            adapter = adapters.get(step.entrypoint.adapter)
            if adapter is None or not callable(getattr(adapter, "invoke", None)):
                return ExecutionResult(plan.plan_id, ExecutionStatus.FAILED, (), ExecutionFailure(
                    ExecutionFailureCode.ADAPTER_MISSING, "a required trusted execution adapter is unavailable"
                ))
        failure = verifier.verify_and_consume(authorization, plan, now=now)
        if failure is not None:
            return ExecutionResult(plan.plan_id, ExecutionStatus.FAILED, (), failure)

        completed: list[ExecutionStepResult] = []
        for step in plan.steps:
            adapter = adapters[step.entrypoint.adapter]
            try:
                inputs = {name: _thaw(value) for name, value in step.inputs}
                outcome = adapter.invoke(step.entrypoint.key, inputs)
                if not isinstance(outcome, AdapterOutcome) or not isinstance(outcome.success, bool):
                    raise TypeError("adapter returned an invalid result")
                summary = _safe_text(outcome.summary)
                if not outcome.success:
                    raise RuntimeError("adapter reported failure")
                completed.append(ExecutionStepResult(
                    step.capability_id, step.entrypoint.adapter, step.entrypoint.key,
                    ExecutionStatus.SUCCESS, summary,
                ))
            except Exception:
                failed = ExecutionStepResult(
                    step.capability_id, step.entrypoint.adapter, step.entrypoint.key,
                    ExecutionStatus.FAILED, "adapter invocation failed",
                    ExecutionFailureCode.ADAPTER_ERROR,
                )
                completed.append(failed)
                status = ExecutionStatus.PARTIAL if len(completed) > 1 else ExecutionStatus.FAILED
                return ExecutionResult(plan.plan_id, status, tuple(completed), ExecutionFailure(
                    ExecutionFailureCode.ADAPTER_ERROR, "adapter invocation failed; sensitive details were suppressed"
                ))
        return ExecutionResult(plan.plan_id, ExecutionStatus.SUCCESS, tuple(completed))
