"""Trusted foreground broker for ODD capability approval.

The broker accepts only an untrusted request envelope, re-discovers and
re-resolves the capability, derives the principal from the OS, obtains explicit
interactive approval, persists an ODD event, and issues an in-memory grant.
Its optional host-side executor handoff is restricted to the side-effect-free
recording adapter; no external execution adapter is available.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import time
from typing import Any, Mapping

from .approval import ApprovalOutcome, ApprovalRequest, ApprovalScopeItem, InputDisclosure
from .approval_cli import CLIApprovalSurface
from .catalog import DirectoryCapabilitySource
from .discovery import DiscoveryProvider
from .execution import (
    AuthorizationDecision, CapabilityExecutor, ExecutionResult,
    HMACAuthorizationAuthority, RecordingExecutionAdapter,
)
from .models import DiscoveryStatus
from .replay import DurableHMACAuthorizationVerifier, SQLiteAuthorizationClaimStore
from .resolution import CapabilityResolver, ResolutionPlan, TrustedEntrypointRegistry
from .approval_store import ApprovalEventReceipt, SQLiteODDApprovalEventStore


POLICY_VERSION = "odd-capability-approval-v1"
REQUEST_MAX_BYTES = 64 * 1024
REQUEST_TTL_SECONDS = 180


@dataclass(frozen=True, slots=True)
class ApprovalCommand:
    capability_id: str
    odd_reference: str
    inputs_by_capability: Mapping[str, Mapping[str, Any]]


@dataclass(frozen=True, slots=True)
class BrokerApprovalResult:
    approved: bool
    plan: ResolutionPlan
    plan_digest: str
    event: ApprovalEventReceipt
    authorization: AuthorizationDecision | None
    reason: str


@dataclass(frozen=True, slots=True)
class BrokerRecordingExecutionResult:
    """Approval plus the result of the broker-owned, side-effect-free adapter."""

    approval: BrokerApprovalResult
    execution: ExecutionResult | None


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def load_approval_command(path: str | Path) -> ApprovalCommand:
    request_path = Path(path).expanduser()
    if request_path.is_symlink() or not request_path.is_file():
        raise ValueError("request must be a regular, non-symlink JSON file")
    if request_path.stat().st_size <= 0 or request_path.stat().st_size > REQUEST_MAX_BYTES:
        raise ValueError("request file has an invalid size")
    with request_path.open("r", encoding="utf-8") as stream:
        raw = json.load(stream, object_pairs_hook=_unique_object)
    if not isinstance(raw, dict) or set(raw) != {"capability_id", "odd_reference", "inputs_by_capability"}:
        raise ValueError("request must contain exactly capability_id, odd_reference, and inputs_by_capability")
    capability_id = raw["capability_id"]
    odd_reference = raw["odd_reference"]
    inputs = raw["inputs_by_capability"]
    if not isinstance(capability_id, str) or not capability_id.strip():
        raise ValueError("capability_id must be a non-empty string")
    if not isinstance(odd_reference, str) or not odd_reference.strip():
        raise ValueError("odd_reference must be a non-empty ODD task path")
    if not isinstance(inputs, dict) or any(
        not isinstance(key, str) or not isinstance(value, dict)
        for key, value in inputs.items()
    ):
        raise ValueError("inputs_by_capability must map capability IDs to input objects")
    return ApprovalCommand(capability_id.strip(), odd_reference.strip(), inputs)


def current_os_principal() -> str:
    """Return an OS-derived identity; never trust username environment variables."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        get_user_name = ctypes.WinDLL("secur32", use_last_error=True).GetUserNameExW
        get_user_name.argtypes = [
            wintypes.ULONG, wintypes.LPWSTR, ctypes.POINTER(wintypes.ULONG)
        ]
        get_user_name.restype = wintypes.BOOL
        name_sam_compatible = 2
        size = wintypes.ULONG(0)
        get_user_name(name_sam_compatible, None, ctypes.byref(size))
        if size.value <= 1 or size.value > 512:
            raise OSError("could not determine Windows logon identity size")
        buffer = ctypes.create_unicode_buffer(size.value)
        if not get_user_name(name_sam_compatible, buffer, ctypes.byref(size)):
            raise OSError("could not obtain Windows logon identity")
        return f"windows-sam:{buffer.value}"
    import pwd
    uid = os.getuid()
    try:
        account = pwd.getpwuid(uid).pw_name
    except KeyError:
        account = str(uid)
    return f"{os.uname().sysname.casefold()}:{uid}:{account}"


def _thaw(value: Any) -> Any:
    if isinstance(value, tuple):
        if all(isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], str) for item in value):
            return {key: _thaw(item) for key, item in value}
        return [_thaw(item) for item in value]
    return value


def _input_disclosures(inputs: tuple[tuple[str, Any], ...], descriptor: Any) -> tuple[InputDisclosure, ...]:
    result = []
    declared_types = {item.name: item.value_type for item in descriptor.inputs}
    for name, frozen_value in inputs:
        value = _thaw(frozen_value)
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
        result.append(InputDisclosure(
            name=name,
            value_type=declared_types.get(name, type(value).__name__)[:32],
            length=len(encoded),
            fingerprint=hashlib.sha256(encoded).hexdigest()[:16],
        ))
    return tuple(result)


def _odd_task(root: Path, reference: str) -> tuple[str, str]:
    relative = Path(reference)
    if relative.is_absolute() or ".." in relative.parts or relative.parts[:3] != (".mentorkit", "odd", "tasks") or len(relative.parts) != 4:
        raise ValueError("odd_reference must identify one file under .mentorkit/odd/tasks/")
    candidate = root / relative
    cursor = root
    for part in relative.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise ValueError("ODD task path cannot traverse symlinks")
    resolved = candidate.resolve(strict=True)
    if not resolved.is_file() or not resolved.is_relative_to(root / ".mentorkit" / "odd" / "tasks"):
        raise ValueError("ODD reference must resolve to a task file inside this project")
    if resolved.stat().st_size > 256 * 1024:
        raise ValueError("ODD task exceeds the inspection size limit")
    content = resolved.read_text(encoding="utf-8")
    title = next((line.lstrip("# ").strip() for line in content.splitlines() if line.startswith("# ")), relative.name)
    status_line = next(
        (line.strip() for line in content.splitlines()
         if re.match(r"^\s*(?:\*\*)?Status\s*:", line, re.IGNORECASE)),
        None,
    )
    if status_line is None:
        raise ValueError("ODD task must declare an explicit Status field")
    status_value = re.sub(r"[*_]", "", status_line.split(":", 1)[1]).strip()
    if re.search(r"\b(complete|completed|closed|done|cancelled|canceled)\b", status_value, re.IGNORECASE):
        raise ValueError("ODD task is not active; a completed or closed task cannot authorize a new capability approval")
    lines = content.splitlines()
    objective_index = next(
        (index for index, line in enumerate(lines)
         if re.match(r"^\s*#{2,3}\s+Objective\b", line, re.IGNORECASE)),
        None,
    )
    if objective_index is None:
        raise ValueError("ODD task must declare an Objective section for informed capability approval")
    objective_lines = []
    for line in lines[objective_index + 1:]:
        if re.match(r"^\s*#{1,6}\s+", line):
            break
        if line.strip():
            objective_lines.append(line.strip())
    objective = re.sub(r"\s+", " ", " ".join(objective_lines)).strip()
    if not objective:
        raise ValueError("ODD task Objective section must contain a summary")
    summary = f"{title} — {status_value} — Objective: {objective}"
    return relative.as_posix(), summary[:512]


def _scope_payload(scope: tuple[ApprovalScopeItem, ...]) -> list[dict[str, Any]]:
    return [{
        "capability_id": item.capability_id,
        "name": item.name,
        "description": item.description,
        "source": item.source,
        "descriptor_fingerprint": item.descriptor_fingerprint,
        "version": item.version,
        "adapter": item.adapter,
        "entrypoint_key": item.entrypoint_key,
        "permissions": list(item.permissions),
        "effects": list(item.effects),
        "outputs": [list(value) for value in item.outputs],
        "inputs": [{
            "name": value.name, "type": value.value_type, "length": value.length,
            "fingerprint": value.fingerprint,
        } for value in item.inputs],
    } for item in scope]


class CapabilityApprovalBroker:
    """Foreground broker; signing, replay state, and recording adapter stay host-local."""

    def __init__(
        self,
        *,
        project_root: str | Path,
        catalog_dir: str | Path,
        entrypoints: TrustedEntrypointRegistry,
        database: str | Path,
    ):
        self.project_root = Path(project_root).expanduser().resolve(strict=True)
        self.catalog_dir = Path(catalog_dir).expanduser()
        if not self.project_root.is_dir():
            raise ValueError("project_root must be a directory")
        if not isinstance(entrypoints, TrustedEntrypointRegistry):
            raise ValueError("trusted host entrypoint registry is required")
        self.entrypoints = entrypoints
        self._approval_surface = CLIApprovalSurface()
        self._broker_instance_id = secrets.token_hex(16)
        key = secrets.token_bytes(32)
        self._authority = HMACAuthorizationAuthority(key)
        database_path = Path(database).expanduser()
        database_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if os.name != "nt":
            os.chmod(database_path.parent, 0o700)
        self._claim_store = SQLiteAuthorizationClaimStore(database_path)
        self._verifier = DurableHMACAuthorizationVerifier(
            key, self._claim_store, broker_instance_id=self._broker_instance_id
        )
        self._event_store = SQLiteODDApprovalEventStore(database_path)
        # This is the only adapter enabled by the first broker/executor integration.
        # It is broker-owned and records field names only; it performs no effects.
        self._recording_adapter = RecordingExecutionAdapter()

    def close(self) -> None:
        self._event_store.close()
        self._claim_store.close()

    def approve(
        self, command: ApprovalCommand, *, required_adapter: str | None = None
    ) -> BrokerApprovalResult:
        if not isinstance(command, ApprovalCommand):
            raise TypeError("command must be an ApprovalCommand")
        odd_reference, odd_summary = _odd_task(self.project_root, command.odd_reference)
        inventory = DiscoveryProvider([DirectoryCapabilitySource(self.catalog_dir)]).discover().inventory
        if inventory.status is not DiscoveryStatus.SUCCESS:
            raise RuntimeError("capability inventory is not complete; approval is unavailable")
        matches = [item for item in inventory.descriptors if item.id == command.capability_id]
        if len(matches) != 1:
            raise ValueError("requested capability is absent or ambiguous in the current catalog")
        resolution = CapabilityResolver().resolve(
            inventory, matches[0],
            inputs_by_capability=command.inputs_by_capability,
            entrypoints=self.entrypoints,
        )
        if not resolution.success or resolution.plan is None:
            failure = resolution.failure
            raise ValueError(f"capability resolution failed: {failure.code.value if failure else 'unknown'}")
        plan = resolution.plan
        for step in plan.steps:
            if not step.permissions or not step.effects:
                raise ValueError(
                    f"capability {step.capability_id} must explicitly declare permissions and effects before approval"
                )
            if required_adapter is not None and step.entrypoint.adapter != required_adapter:
                raise ValueError(
                    "recording-only execution rejects unsupported adapter namespaces"
                )
        principal = current_os_principal()
        if not isinstance(principal, str) or not principal.strip():
            raise RuntimeError("OS principal could not be established")
        now = int(time.time())
        request_id = secrets.token_hex(16)
        scope = []
        descriptors = {item.id: item for item in inventory.descriptors}
        for step in plan.steps:
            descriptor = descriptors[step.capability_id]
            scope.append(ApprovalScopeItem(
                capability_id=step.capability_id,
                name=descriptor.name,
                description=descriptor.description,
                source=descriptor.source,
                descriptor_fingerprint=step.fingerprint,
                version=step.version,
                adapter=step.entrypoint.adapter,
                entrypoint_key=step.entrypoint.key,
                permissions=step.permissions,
                effects=step.effects,
                outputs=step.outputs,
                inputs=_input_disclosures(step.inputs, descriptor),
            ))
        request = ApprovalRequest(
            schema_version=ApprovalRequest.SCHEMA_VERSION,
            request_id=request_id,
            odd_reference=odd_reference,
            principal=principal,
            policy_version=POLICY_VERSION,
            expires_at=now + REQUEST_TTL_SECONDS,
            plan_digest=plan.plan_id,
            scope=tuple(scope),
            odd_summary=odd_summary,
        )
        try:
            outcome = self._approval_surface.request_approval(request)
        except Exception:
            outcome = ApprovalOutcome(request_id, plan.plan_id, False, "approval surface failed")
        if not isinstance(outcome, ApprovalOutcome):
            outcome = ApprovalOutcome(request_id, plan.plan_id, False, "approval surface returned an invalid result")
        if outcome.request_id != request_id or outcome.plan_digest != plan.plan_id:
            outcome = ApprovalOutcome(request_id, plan.plan_id, False, "approval result did not match the current request")
        created_at = int(time.time())
        if outcome.approved and request.expires_at <= created_at:
            outcome = ApprovalOutcome(request_id, plan.plan_id, False, "approval request expired before grant issuance")
        payload = {
            "schema_version": SQLiteODDApprovalEventStore.SCHEMA_VERSION,
            "event_type": "odd.capability.approval",
            "request_id": request_id,
            "project_id": hashlib.sha256(str(self.project_root).encode("utf-8")).hexdigest(),
            "odd_reference": odd_reference,
            "odd_summary": odd_summary,
            "principal": principal,
            "policy_version": POLICY_VERSION,
            "plan_digest": plan.plan_id,
            "decision": "approved" if outcome.approved else "denied",
            "reason": "human confirmation accepted" if outcome.approved else "human approval denied or unavailable",
            "broker_instance_id": self._broker_instance_id,
            "created_at": created_at,
            "scope": _scope_payload(tuple(scope)),
        }
        event = self._event_store.append(payload)
        if not outcome.approved:
            return BrokerApprovalResult(False, plan, plan.plan_id, event, None, "human approval denied or unavailable")
        ttl = min(3600, request.expires_at - created_at)
        if ttl < 1:
            raise RuntimeError("approval expired before authorization could be issued")
        decision = self._authority.issue(
            plan, principal=principal, policy_version=POLICY_VERSION,
            approval_reference=event.event_id, issued_at=created_at, ttl_seconds=ttl,
        )
        return BrokerApprovalResult(True, plan, plan.plan_id, event, decision, "human confirmation accepted; execution remains disabled")


    def approve_and_record(
        self, command: ApprovalCommand
    ) -> BrokerRecordingExecutionResult:
        """Approve and consume a grant using only the broker-owned recording adapter.

        No adapter object or registry is accepted from the caller. The method
        rejects every adapter namespace except the literal "recording" before
        displaying an approval prompt, then delegates exact-plan verification
        and durable one-shot consumption to CapabilityExecutor.
        """
        approval = self.approve(command, required_adapter="recording")
        if not approval.approved or approval.authorization is None:
            return BrokerRecordingExecutionResult(approval, None)
        execution = CapabilityExecutor().execute(
            approval.plan,
            approval.authorization,
            adapters={"recording": self._recording_adapter},
            verifier=self._verifier,
        )
        return BrokerRecordingExecutionResult(approval, execution)
