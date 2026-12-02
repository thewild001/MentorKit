"""Pure, fail-closed capability resolution; never authorizes or executes."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import math
import re
from typing import Any, Iterable, Mapping

from .models import CapabilityDescriptor, EntrypointRef, InventorySnapshot


class ResolutionCode(str, Enum):
    INVENTORY_INCOMPLETE = "INVENTORY_INCOMPLETE"
    CAPABILITY_NOT_FOUND = "CAPABILITY_NOT_FOUND"
    STALE_SELECTION = "STALE_SELECTION"
    INVALID_VERSION = "INVALID_VERSION"
    INVALID_CONSTRAINT = "INVALID_CONSTRAINT"
    DEPENDENCY_NOT_FOUND = "DEPENDENCY_NOT_FOUND"
    INCOMPATIBLE_VERSION = "INCOMPATIBLE_VERSION"
    DEPENDENCY_CYCLE = "DEPENDENCY_CYCLE"
    INVALID_INPUT = "INVALID_INPUT"
    MISSING_INPUT = "MISSING_INPUT"
    UNKNOWN_INPUT = "UNKNOWN_INPUT"
    ENTRYPOINT_MISSING = "ENTRYPOINT_MISSING"
    ENTRYPOINT_UNTRUSTED = "ENTRYPOINT_UNTRUSTED"
    INVALID_PLAN = "INVALID_PLAN"


@dataclass(frozen=True, slots=True)
class ResolutionFailure:
    code: ResolutionCode
    message: str
    capability_id: str | None = None


@dataclass(frozen=True, slots=True)
class ResolvedEntrypoint:
    adapter: str
    key: str


class TrustedEntrypointRegistry:
    """Allowlist of adapter-owned keys. It stores references, never callables."""

    def __init__(self, entries: Mapping[str, Iterable[str]]):
        if not isinstance(entries, Mapping):
            raise ValueError("entries must be a mapping of adapter IDs to keys")
        normalized: dict[str, tuple[str, ...]] = {}
        token = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")
        for adapter, keys in entries.items():
            if not isinstance(adapter, str) or not token.fullmatch(adapter) or ".." in adapter:
                raise ValueError("adapter IDs must be safe identifiers")
            if isinstance(keys, (str, bytes)):
                raise ValueError("entrypoint keys must be an iterable of identifiers, not a string")
            try:
                key_values = tuple(keys)
            except TypeError as exc:
                raise ValueError("entrypoint keys must be iterable") from exc
            if any(not isinstance(key, str) or not token.fullmatch(key) or ".." in key for key in key_values):
                raise ValueError("entrypoint keys must be safe identifiers")
            normalized[adapter] = tuple(sorted(set(key_values)))
        self._entries = tuple(sorted(normalized.items()))

    def resolve(self, reference: EntrypointRef) -> ResolvedEntrypoint | None:
        allowed = dict(self._entries).get(reference.adapter)
        if allowed is None or reference.key not in allowed:
            return None
        return ResolvedEntrypoint(reference.adapter, reference.key)


@dataclass(frozen=True, slots=True)
class ResolvedCapability:
    capability_id: str
    version: str
    fingerprint: str
    entrypoint: ResolvedEntrypoint
    inputs: tuple[tuple[str, Any], ...]
    dependencies: tuple[str, ...]
    permissions: tuple[str, ...]
    effects: tuple[str, ...]
    idempotent: bool
    outputs: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class ResolutionPlan:
    plan_id: str
    snapshot_id: str
    root_id: str
    root_version: str
    root_fingerprint: str
    resolver_version: str
    steps: tuple[ResolvedCapability, ...]


@dataclass(frozen=True, slots=True)
class ResolutionResult:
    plan: ResolutionPlan | None = None
    failure: ResolutionFailure | None = None

    @property
    def success(self) -> bool:
        return self.plan is not None and self.failure is None


def compute_plan_digest(plan: ResolutionPlan) -> str:
    """Return the canonical integrity digest for every execution-relevant plan field."""
    if not isinstance(plan, ResolutionPlan):
        raise ValueError("plan must be a ResolutionPlan")
    required = (plan.snapshot_id, plan.root_id, plan.root_version,
                plan.root_fingerprint, plan.resolver_version)
    if any(not isinstance(value, str) or not value.strip() for value in required):
        raise ValueError("plan metadata must contain non-empty strings")
    if not isinstance(plan.steps, tuple) or not plan.steps:
        raise ValueError("plan must contain at least one resolved step")
    if any(not isinstance(step, ResolvedCapability) for step in plan.steps):
        raise ValueError("plan contains an invalid resolved step")
    root = plan.steps[-1]
    if (root.capability_id != plan.root_id or root.version != plan.root_version
            or root.fingerprint != plan.root_fingerprint):
        raise ValueError("plan root metadata does not match its final step")
    for step in plan.steps:
        if not isinstance(step.idempotent, bool):
            raise ValueError("plan idempotency declaration must be boolean")
        if (not isinstance(step.outputs, tuple) or any(
            not isinstance(item, tuple) or len(item) != 2
            or not isinstance(item[0], str)
            or item[1] not in {"string", "integer", "number", "boolean"}
            for item in step.outputs
        )):
            raise ValueError("plan output schema is malformed")
        if not isinstance(step.entrypoint, ResolvedEntrypoint):
            raise ValueError("plan contains an invalid entrypoint")
        values = (step.capability_id, step.version, step.fingerprint,
                  step.entrypoint.adapter, step.entrypoint.key)
        if any(not isinstance(value, str) or not value.strip() for value in values):
            raise ValueError("plan contains malformed execution identifiers")
        if any(not isinstance(value, tuple) for value in
               (step.inputs, step.dependencies, step.permissions, step.effects)):
            raise ValueError("plan contains malformed execution collections")
    payload = {
        "snapshot_id": plan.snapshot_id,
        "root_id": plan.root_id,
        "root_version": plan.root_version,
        "root_fingerprint": plan.root_fingerprint,
        "resolver_version": plan.resolver_version,
        "steps": [
            {
                "id": step.capability_id,
                "version": step.version,
                "fingerprint": step.fingerprint,
                "entrypoint": (step.entrypoint.adapter, step.entrypoint.key),
                "inputs": step.inputs,
                "dependencies": step.dependencies,
                "permissions": step.permissions,
                "effects": step.effects,
                "idempotent": step.idempotent,
                "outputs": step.outputs,
            }
            for step in plan.steps
        ],
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=list)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class _ResolutionFault(Exception):
    def __init__(self, code: ResolutionCode, message: str, capability_id: str | None = None):
        super().__init__(message)
        self.code = code
        self.capability_id = capability_id


_VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")
_CONSTRAINT = re.compile(r"(==|=|>=|>|<=|<)?\s*(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")


def _version(value: str, capability_id: str) -> tuple[int, int, int]:
    match = _VERSION.fullmatch(value)
    if not match:
        raise _ResolutionFault(
            ResolutionCode.INVALID_VERSION,
            "version must use stable MAJOR.MINOR.PATCH notation",
            capability_id,
        )
    return tuple(int(part) for part in match.groups())


def _satisfies(version: str, constraint: str, capability_id: str) -> bool:
    actual = _version(version, capability_id)
    clauses = constraint.split(",")
    if not clauses or any(not clause.strip() for clause in clauses):
        raise _ResolutionFault(ResolutionCode.INVALID_CONSTRAINT, "invalid empty version constraint", capability_id)
    parsed = []
    for clause in clauses:
        match = _CONSTRAINT.fullmatch(clause.strip())
        if not match:
            raise _ResolutionFault(
                ResolutionCode.INVALID_CONSTRAINT,
                "version constraints support exact, ==, >=, >, <=, < and comma-separated AND clauses",
                capability_id,
            )
        parsed.append((match.group(1) or "=", tuple(int(part) for part in match.groups()[1:])))
    for operator, expected in parsed:
        valid = {
            "=": actual == expected, "==": actual == expected,
            ">=": actual >= expected, ">": actual > expected,
            "<=": actual <= expected, "<": actual < expected,
        }[operator]
        if not valid:
            return False
    return True


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return tuple((str(key), _freeze(item)) for key, item in sorted(value.items(), key=lambda pair: str(pair[0])))
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("input numbers must be finite")
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise ValueError(f"unsupported input value: {type(value).__name__}")


def _thaw(value: Any) -> Any:
    if isinstance(value, tuple):
        if all(isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], str) for item in value):
            return {key: _thaw(item) for key, item in value}
        return [_thaw(item) for item in value]
    return value


def _matches_type(value: Any, value_type: str) -> bool:
    if value_type == "string":
        return isinstance(value, str)
    if value_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if value_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if value_type == "boolean":
        return isinstance(value, bool)
    return False


def _normalize_inputs(
    descriptor: CapabilityDescriptor, supplied: Mapping[str, Any] | None
) -> tuple[tuple[str, Any], ...]:
    if not isinstance(supplied, Mapping):
        raise _ResolutionFault(ResolutionCode.INVALID_INPUT, "inputs must be a mapping", descriptor.id)
    if any(not isinstance(key, str) for key in supplied):
        raise _ResolutionFault(ResolutionCode.INVALID_INPUT, "input names must be strings", descriptor.id)
    specs = {spec.name: spec for spec in descriptor.inputs}
    unknown = sorted(set(supplied) - set(specs))
    if unknown:
        raise _ResolutionFault(
            ResolutionCode.UNKNOWN_INPUT,
            f"unknown input keys: {', '.join(str(key) for key in unknown)}",
            descriptor.id,
        )
    normalized: list[tuple[str, Any]] = []
    for name, spec in sorted(specs.items()):
        if name in supplied:
            value = supplied[name]
        elif spec.has_default:
            value = _thaw(spec.default)
        elif spec.required:
            raise _ResolutionFault(ResolutionCode.MISSING_INPUT, f"required input is missing: {name}", descriptor.id)
        else:
            continue
        if not _matches_type(value, spec.value_type):
            raise _ResolutionFault(ResolutionCode.INVALID_INPUT, f"input {name} must be {spec.value_type}", descriptor.id)
        if spec.enum and value not in spec.enum:
            raise _ResolutionFault(ResolutionCode.INVALID_INPUT, f"input {name} is not an allowed value", descriptor.id)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if spec.minimum is not None and value < spec.minimum:
                raise _ResolutionFault(ResolutionCode.INVALID_INPUT, f"input {name} is below its minimum", descriptor.id)
            if spec.maximum is not None and value > spec.maximum:
                raise _ResolutionFault(ResolutionCode.INVALID_INPUT, f"input {name} exceeds its maximum", descriptor.id)
        if isinstance(value, str):
            if spec.min_length is not None and len(value) < spec.min_length:
                raise _ResolutionFault(ResolutionCode.INVALID_INPUT, f"input {name} is shorter than its minimum length", descriptor.id)
            if spec.max_length is not None and len(value) > spec.max_length:
                raise _ResolutionFault(ResolutionCode.INVALID_INPUT, f"input {name} exceeds its maximum length", descriptor.id)
        normalized.append((name, _freeze(value)))
    return tuple(normalized)


class CapabilityResolver:
    """Resolves exact inventory descriptors into immutable plans, without execution."""

    VERSION = "1"

    def resolve(
        self,
        inventory: InventorySnapshot,
        selected: CapabilityDescriptor,
        *,
        inputs_by_capability: Mapping[str, Mapping[str, Any]] | None = None,
        entrypoints: TrustedEntrypointRegistry,
    ) -> ResolutionResult:
        try:
            if not isinstance(inventory, InventorySnapshot):
                raise ValueError("inventory must be an InventorySnapshot")
            if not isinstance(selected, CapabilityDescriptor):
                raise ValueError("selected must be a CapabilityDescriptor")
            if not isinstance(entrypoints, TrustedEntrypointRegistry):
                raise ValueError("entrypoints must be a TrustedEntrypointRegistry")
            if not inventory.complete:
                raise _ResolutionFault(
                    ResolutionCode.INVENTORY_INCOMPLETE,
                    "resolution requires a complete discovery inventory",
                    selected.id,
                )
            matches = [item for item in inventory.descriptors if item.id == selected.id]
            if not matches:
                raise _ResolutionFault(ResolutionCode.CAPABILITY_NOT_FOUND, "capability is absent from this inventory", selected.id)
            if len(matches) != 1 or matches[0].fingerprint() != selected.fingerprint():
                raise _ResolutionFault(ResolutionCode.STALE_SELECTION, "selected descriptor does not match the inventory snapshot", selected.id)
            supplied = {} if inputs_by_capability is None else inputs_by_capability
            if not isinstance(supplied, Mapping) or any(not isinstance(key, str) for key in supplied):
                raise ValueError("inputs_by_capability must map capability IDs to input mappings")
            ordered: list[ResolvedCapability] = []
            visited: dict[str, CapabilityDescriptor] = {}
            active: list[str] = []

            def visit(descriptor: CapabilityDescriptor) -> None:
                if descriptor.id in active:
                    cycle = " -> ".join(active + [descriptor.id])
                    raise _ResolutionFault(ResolutionCode.DEPENDENCY_CYCLE, f"dependency cycle detected: {cycle}", descriptor.id)
                if descriptor.id in visited:
                    if visited[descriptor.id].fingerprint() != descriptor.fingerprint():
                        raise _ResolutionFault(ResolutionCode.STALE_SELECTION, "dependency identity resolved inconsistently", descriptor.id)
                    return
                _version(descriptor.version, descriptor.id)
                if descriptor.entrypoint is None:
                    raise _ResolutionFault(ResolutionCode.ENTRYPOINT_MISSING, "capability has no declared entrypoint", descriptor.id)
                resolved_entrypoint = entrypoints.resolve(descriptor.entrypoint)
                if resolved_entrypoint is None:
                    raise _ResolutionFault(ResolutionCode.ENTRYPOINT_UNTRUSTED, "entrypoint is not present in the trusted registry", descriptor.id)
                active.append(descriptor.id)
                dependency_ids: list[str] = []
                for dependency in descriptor.dependencies:
                    dep_matches = [item for item in inventory.descriptors if item.id == dependency.capability_id]
                    if not dep_matches:
                        raise _ResolutionFault(ResolutionCode.DEPENDENCY_NOT_FOUND, f"dependency not found: {dependency.capability_id}", descriptor.id)
                    if len(dep_matches) != 1:
                        raise _ResolutionFault(ResolutionCode.STALE_SELECTION, "dependency identity is ambiguous", dependency.capability_id)
                    dependency_descriptor = dep_matches[0]
                    if not _satisfies(dependency_descriptor.version, dependency.version_constraint, descriptor.id):
                        raise _ResolutionFault(
                            ResolutionCode.INCOMPATIBLE_VERSION,
                            f"dependency {dependency.capability_id} version {dependency_descriptor.version} does not satisfy {dependency.version_constraint}",
                            descriptor.id,
                        )
                    visit(dependency_descriptor)
                    dependency_ids.append(dependency.capability_id)
                active.pop()
                try:
                    normalized = _normalize_inputs(descriptor, supplied.get(descriptor.id, {}))
                except (TypeError, ValueError) as exc:
                    if isinstance(exc, _ResolutionFault):
                        raise
                    raise _ResolutionFault(ResolutionCode.INVALID_INPUT, str(exc), descriptor.id) from exc
                visited[descriptor.id] = descriptor
                ordered.append(ResolvedCapability(
                    capability_id=descriptor.id,
                    version=descriptor.version,
                    fingerprint=descriptor.fingerprint(),
                    entrypoint=resolved_entrypoint,
                    inputs=normalized,
                    dependencies=tuple(sorted(dependency_ids)),
                    permissions=descriptor.permissions,
                    effects=descriptor.effects,
                    idempotent=descriptor.idempotent,
                    outputs=descriptor.outputs,
                ))

            visit(matches[0])
            unknown_input_targets = sorted(set(supplied) - set(visited))
            if unknown_input_targets:
                raise _ResolutionFault(
                    ResolutionCode.INVALID_INPUT,
                    f"input payload supplied for capabilities outside the dependency graph: {', '.join(unknown_input_targets)}",
                    selected.id,
                )
            unsigned_plan = ResolutionPlan(
                plan_id="", snapshot_id=inventory.snapshot_id,
                root_id=selected.id, root_version=selected.version,
                root_fingerprint=selected.fingerprint(),
                resolver_version=self.VERSION, steps=tuple(ordered),
            )
            return ResolutionResult(plan=ResolutionPlan(
                plan_id=compute_plan_digest(unsigned_plan),
                snapshot_id=unsigned_plan.snapshot_id,
                root_id=unsigned_plan.root_id,
                root_version=unsigned_plan.root_version,
                root_fingerprint=unsigned_plan.root_fingerprint,
                resolver_version=unsigned_plan.resolver_version,
                steps=unsigned_plan.steps,
            ))
        except _ResolutionFault as fault:
            return ResolutionResult(failure=ResolutionFailure(fault.code, str(fault), fault.capability_id))
