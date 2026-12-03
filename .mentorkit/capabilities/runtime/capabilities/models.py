"""Immutable data contracts for capability discovery and selection.

This module intentionally contains no resolver, authorization, or execution code.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import math
import re
from typing import Any, Mapping


class DiscoveryStatus(str, Enum):
    SUCCESS = "SUCCESS"
    PARTIAL = "PARTIAL"
    UNAVAILABLE = "UNAVAILABLE"


class DiagnosticCode(str, Enum):
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
    INVALID_DESCRIPTOR = "INVALID_DESCRIPTOR"
    IDENTITY_CONFLICT = "IDENTITY_CONFLICT"


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return tuple((str(k), _freeze(v)) for k, v in sorted(value.items(), key=lambda item: str(item[0])))
    if isinstance(value, list):
        return tuple(_freeze(v) for v in value)
    if isinstance(value, tuple):
        return tuple(_freeze(v) for v in value)
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("metadata numbers must be finite")
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise ValueError(f"unsupported metadata value: {type(value).__name__}")


def _input_value_matches(value: Any, value_type: str) -> bool:
    if value_type == "string":
        return isinstance(value, str)
    if value_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if value_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if value_type == "boolean":
        return isinstance(value, bool)
    return False


def _string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _string_tuple(value: Any, field: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, (list, tuple)) or any(not isinstance(x, str) or not x.strip() for x in value):
        raise ValueError(f"{field} must be a list of non-empty strings")
    return tuple(sorted({x.strip().casefold() for x in value}))


@dataclass(frozen=True, slots=True)
class DependencySpec:
    capability_id: str
    version_constraint: str


@dataclass(frozen=True, slots=True)
class InputSpec:
    name: str
    value_type: str
    required: bool = True
    has_default: bool = False
    default: Any = None
    enum: tuple[Any, ...] = ()
    minimum: int | float | None = None
    maximum: int | float | None = None
    min_length: int | None = None
    max_length: int | None = None


@dataclass(frozen=True, slots=True)
class EntrypointRef:
    adapter: str
    key: str


@dataclass(frozen=True, slots=True)
class CapabilityDescriptor:
    id: str
    name: str
    version: str
    description: str
    source: str
    kind: str
    tags: tuple[str, ...] = ()
    runtimes: tuple[str, ...] = ()
    platforms: tuple[str, ...] = ()
    repositories: tuple[str, ...] = ()
    required_inputs: tuple[str, ...] = ()
    dependencies: tuple[DependencySpec, ...] = ()
    inputs: tuple[InputSpec, ...] = ()
    entrypoint: EntrypointRef | None = None
    permissions: tuple[str, ...] = ()
    effects: tuple[str, ...] = ()
    idempotent: bool = False
    outputs: tuple[tuple[str, str], ...] = ()
    metadata: tuple[tuple[str, Any], ...] = ()

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any], *, source_id: str) -> "CapabilityDescriptor":
        if not isinstance(raw, Mapping):
            raise ValueError("descriptor must be a mapping")
        source = _string(raw.get("source", source_id), "source")
        if source != source_id:
            raise ValueError("source must match the configured source_id")
        identifier = _string(raw.get("id"), "id")
        if (not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{1,254}", identifier)
                or not any(separator in identifier for separator in (":", "/"))):
            raise ValueError("id must be a namespaced stable identifier (2-255 safe characters)")
        version = _string(raw.get("version"), "version")
        if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z.+-]{0,63}", version):
            raise ValueError("version must be a non-empty version token")
        name = _string(raw.get("name"), "name")
        description = _string(raw.get("description"), "description")
        kind = _string(raw.get("kind"), "kind").casefold()
        required = _string_tuple(raw.get("required_inputs", ()), "required_inputs")
        dependencies_raw = raw.get("dependencies", ())
        if not isinstance(dependencies_raw, (list, tuple)):
            raise ValueError("dependencies must be a list")
        dependencies = []
        for index, dependency in enumerate(dependencies_raw):
            if not isinstance(dependency, Mapping):
                raise ValueError(f"dependencies[{index}] must be a mapping")
            if set(dependency) - {"id", "version"}:
                raise ValueError(f"dependencies[{index}] contains unsupported fields")
            dep_id = _string(dependency.get("id"), f"dependencies[{index}].id")
            if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{1,254}", dep_id) or not any(x in dep_id for x in (":", "/")):
                raise ValueError(f"dependencies[{index}].id must be namespaced")
            constraint = _string(dependency.get("version"), f"dependencies[{index}].version")
            dependencies.append(DependencySpec(dep_id, constraint))
        if len({item.capability_id for item in dependencies}) != len(dependencies):
            raise ValueError("dependencies cannot repeat a capability id")
        inputs_raw = raw.get("inputs", ())
        if not isinstance(inputs_raw, (list, tuple)):
            raise ValueError("inputs must be a list")
        inputs_by_name: dict[str, InputSpec] = {}
        supported_types = {"string", "integer", "number", "boolean"}
        for index, spec in enumerate(inputs_raw):
            if not isinstance(spec, Mapping):
                raise ValueError(f"inputs[{index}] must be a mapping")
            if set(spec) - {"name", "type", "required", "default", "enum", "minimum", "maximum", "min_length", "max_length"}:
                raise ValueError(f"inputs[{index}] contains unsupported fields")
            input_name = _string(spec.get("name"), f"inputs[{index}].name").casefold()
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,63}", input_name):
                raise ValueError(f"inputs[{index}].name must be a safe identifier")
            value_type = _string(spec.get("type"), f"inputs[{index}].type").casefold()
            if value_type not in supported_types:
                raise ValueError(f"inputs[{index}].type is unsupported")
            required_flag = spec.get("required", True)
            if not isinstance(required_flag, bool):
                raise ValueError(f"inputs[{index}].required must be boolean")
            has_default = "default" in spec
            default = _freeze(spec.get("default")) if has_default else None
            enum_raw = spec.get("enum", ())
            if not isinstance(enum_raw, (list, tuple)):
                raise ValueError(f"inputs[{index}].enum must be a list")
            enum_values = tuple(_freeze(value) for value in enum_raw)
            if any(not _input_value_matches(value, value_type) for value in enum_values):
                raise ValueError(f"inputs[{index}].enum values must match {value_type}")
            if len(set(enum_values)) != len(enum_values):
                raise ValueError(f"inputs[{index}].enum values must be unique")
            if has_default and not _input_value_matches(default, value_type):
                raise ValueError(f"inputs[{index}].default must match {value_type}")
            minimum = spec.get("minimum")
            maximum = spec.get("maximum")
            for bound_name, bound in (("minimum", minimum), ("maximum", maximum)):
                if bound is not None and (isinstance(bound, bool) or not isinstance(bound, (int, float)) or not math.isfinite(bound)):
                    raise ValueError(f"inputs[{index}].{bound_name} must be a finite number")
            min_length = spec.get("min_length")
            max_length = spec.get("max_length")
            for bound_name, bound in (("min_length", min_length), ("max_length", max_length)):
                if bound is not None and (isinstance(bound, bool) or not isinstance(bound, int) or bound < 0):
                    raise ValueError(f"inputs[{index}].{bound_name} must be a non-negative integer")
            if (minimum is not None or maximum is not None) and value_type not in {"integer", "number"}:
                raise ValueError(f"inputs[{index}] numeric bounds require integer or number type")
            if (min_length is not None or max_length is not None) and value_type != "string":
                raise ValueError(f"inputs[{index}] length bounds require string type")
            if minimum is not None and maximum is not None and minimum > maximum:
                raise ValueError(f"inputs[{index}] minimum exceeds maximum")
            if min_length is not None and max_length is not None and min_length > max_length:
                raise ValueError(f"inputs[{index}] min_length exceeds max_length")
            if has_default:
                if enum_values and default not in enum_values:
                    raise ValueError(f"inputs[{index}].default is not an allowed enum value")
                if isinstance(default, (int, float)) and not isinstance(default, bool):
                    if minimum is not None and default < minimum:
                        raise ValueError(f"inputs[{index}].default is below minimum")
                    if maximum is not None and default > maximum:
                        raise ValueError(f"inputs[{index}].default exceeds maximum")
                if isinstance(default, str):
                    if min_length is not None and len(default) < min_length:
                        raise ValueError(f"inputs[{index}].default is shorter than min_length")
                    if max_length is not None and len(default) > max_length:
                        raise ValueError(f"inputs[{index}].default exceeds max_length")
            if input_name in inputs_by_name:
                raise ValueError(f"duplicate input schema name: {input_name}")
            inputs_by_name[input_name] = InputSpec(
                input_name, value_type, required_flag, has_default, default,
                enum_values, minimum, maximum, min_length, max_length,
            )
        for legacy_name in required:
            if legacy_name not in inputs_by_name:
                inputs_by_name[legacy_name] = InputSpec(legacy_name, "string", True)
            elif not inputs_by_name[legacy_name].required:
                raise ValueError(f"required_inputs conflicts with optional schema: {legacy_name}")
        entrypoint_raw = raw.get("entrypoint")
        entrypoint = None
        if entrypoint_raw is not None:
            if not isinstance(entrypoint_raw, Mapping) or set(entrypoint_raw) - {"adapter", "key"}:
                raise ValueError("entrypoint must contain only adapter and key")
            adapter = _string(entrypoint_raw.get("adapter"), "entrypoint.adapter")
            key = _string(entrypoint_raw.get("key"), "entrypoint.key")
            safe_ref = r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}"
            if not re.fullmatch(safe_ref, adapter) or not re.fullmatch(safe_ref, key) or ".." in adapter or ".." in key:
                raise ValueError("entrypoint adapter and key must be safe identifiers, not commands or paths")
            entrypoint = EntrypointRef(adapter, key)
        permissions = _string_tuple(raw.get("permissions", ()), "permissions")
        effects = _string_tuple(raw.get("effects", ()), "effects")
        idempotent = raw.get("idempotent", False)
        if not isinstance(idempotent, bool):
            raise ValueError("idempotent must be boolean")
        outputs_raw = raw.get("outputs", {})
        if not isinstance(outputs_raw, Mapping):
            raise ValueError("outputs must be a mapping of field names to scalar types")
        output_types = {"string", "integer", "number", "boolean"}
        outputs = []
        for output_name, output_type in outputs_raw.items():
            normalized_name = _string(output_name, "outputs field").casefold()
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,63}", normalized_name):
                raise ValueError("outputs field names must be safe identifiers")
            if normalized_name in {name for name, _ in outputs}:
                raise ValueError("outputs field names must be unique after normalization")
            normalized_type = _string(output_type, f"outputs.{normalized_name}").casefold()
            if normalized_type not in output_types:
                raise ValueError("outputs support only string, integer, number, and boolean")
            outputs.append((normalized_name, normalized_type))
        outputs = tuple(sorted(outputs))
        known = {
            "id", "name", "version", "description", "source", "kind", "tags",
            "runtimes", "platforms", "repositories", "required_inputs", "dependencies",
            "inputs", "entrypoint", "permissions", "effects", "idempotent", "outputs",
        }
        extra = {str(k): v for k, v in raw.items() if k not in known}
        return cls(
            id=identifier, name=name, version=version, description=description,
            source=source, kind=kind,
            tags=_string_tuple(raw.get("tags", ()), "tags"),
            runtimes=_string_tuple(raw.get("runtimes", ()), "runtimes"),
            platforms=_string_tuple(raw.get("platforms", ()), "platforms"),
            repositories=_string_tuple(raw.get("repositories", ()), "repositories"),
            required_inputs=required,
            dependencies=tuple(sorted(dependencies, key=lambda item: item.capability_id.casefold())),
            inputs=tuple(sorted(inputs_by_name.values(), key=lambda item: item.name.casefold())),
            entrypoint=entrypoint, permissions=permissions, effects=effects,
            idempotent=idempotent, outputs=outputs, metadata=_freeze(extra),
        )

    def fingerprint(self) -> str:
        payload = {
            "id": self.id, "name": self.name, "version": self.version,
            "description": self.description, "source": self.source, "kind": self.kind,
            "tags": self.tags, "runtimes": self.runtimes, "platforms": self.platforms,
            "repositories": self.repositories, "required_inputs": self.required_inputs,
            "dependencies": [(item.capability_id, item.version_constraint) for item in self.dependencies],
            "inputs": [
                (item.name, item.value_type, item.required, item.has_default, item.default,
                 item.enum, item.minimum, item.maximum, item.min_length, item.max_length)
                for item in self.inputs
            ],
            "entrypoint": (self.entrypoint.adapter, self.entrypoint.key) if self.entrypoint else None,
            "permissions": self.permissions, "effects": self.effects,
            "idempotent": self.idempotent, "outputs": self.outputs, "metadata": self.metadata,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=list)
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def validate_capability_output(schema: tuple[tuple[str, str], ...], output: Any) -> None:
    """Validate a declared flat JSON-scalar output contract; never coerces values."""
    if not isinstance(schema, tuple) or any(
        not isinstance(item, tuple) or len(item) != 2
        or not isinstance(item[0], str) or item[1] not in {"string", "integer", "number", "boolean"}
        for item in schema
    ):
        raise ValueError("output schema is malformed")
    if not schema:
        if output is not None:
            raise ValueError("capability did not declare structured outputs")
        return
    if not isinstance(output, Mapping) or set(output) != {name for name, _ in schema}:
        raise ValueError("output fields do not match the declared contract")
    for name, value_type in schema:
        value = output[name]
        if not _input_value_matches(value, value_type):
            raise ValueError(f"output field {name} must be {value_type}")
        if isinstance(value, str) and len(value) > 4096:
            raise ValueError(f"output field {name} exceeds the maximum length")


@dataclass(frozen=True, slots=True)
class DiscoveryDiagnostic:
    code: DiagnosticCode
    source_id: str
    message: str
    capability_id: str | None = None


@dataclass(frozen=True, slots=True)
class InventorySnapshot:
    snapshot_id: str
    descriptors: tuple[CapabilityDescriptor, ...]
    sources: tuple[str, ...]
    status: DiscoveryStatus
    diagnostics: tuple[DiscoveryDiagnostic, ...]

    @property
    def complete(self) -> bool:
        return self.status is DiscoveryStatus.SUCCESS


@dataclass(frozen=True, slots=True)
class DiscoveryResult:
    inventory: InventorySnapshot


@dataclass(frozen=True, slots=True)
class SelectionRequest:
    query: str
    kind: str | None = None
    runtime: str | None = None
    platform: str | None = None
    repository: str | None = None
    available_inputs: tuple[str, ...] = ()
    max_results: int = 10
    preferred_tags: tuple[str, ...] = ()

    def validated(self) -> "SelectionRequest":
        if not isinstance(self.query, str) or not self.query.strip():
            raise ValueError("query must be a non-empty string")
        for field in ("kind", "runtime", "platform", "repository"):
            value = getattr(self, field)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"{field} must be None or a non-empty string")
        if isinstance(self.max_results, bool) or not isinstance(self.max_results, int):
            raise ValueError("max_results must be an integer")
        if not 1 <= self.max_results <= 100:
            raise ValueError("max_results must be between 1 and 100")
        if not isinstance(self.available_inputs, tuple) or any(not isinstance(x, str) or not x.strip() for x in self.available_inputs):
            raise ValueError("available_inputs must be a tuple of non-empty strings")
        if not isinstance(self.preferred_tags, tuple) or any(not isinstance(x, str) or not x.strip() for x in self.preferred_tags):
            raise ValueError("preferred_tags must be a tuple of non-empty strings")
        return SelectionRequest(
            query=self.query.strip().casefold(),
            kind=self.kind.strip().casefold() if self.kind else None,
            runtime=self.runtime.strip().casefold() if self.runtime else None,
            platform=self.platform.strip().casefold() if self.platform else None,
            repository=self.repository.strip().casefold() if self.repository else None,
            available_inputs=tuple(sorted({x.strip().casefold() for x in self.available_inputs})),
            preferred_tags=tuple(sorted({x.strip().casefold() for x in self.preferred_tags})),
            max_results=self.max_results,
        )


@dataclass(frozen=True, slots=True)
class CapabilityFeedbackSignal:
    capability_id: str
    useful: int = 0
    incorrect: int = 0
    incomplete: int = 0
    unsafe: int = 0
    other: int = 0

    def validated(self) -> "CapabilityFeedbackSignal":
        if (not isinstance(self.capability_id, str) or not self.capability_id.strip()
                or self.capability_id != self.capability_id.strip() or len(self.capability_id) > 255):
            raise ValueError("feedback signal capability_id must be a trimmed non-empty string of at most 255 characters")
        for field in ("useful", "incorrect", "incomplete", "unsafe", "other"):
            value = getattr(self, field)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > 1_000_000:
                raise ValueError(f"feedback signal {field} must be an integer between 0 and 1000000")
        return self


@dataclass(frozen=True, slots=True)
class RankingProfile:
    version: int = 1
    feedback: tuple[CapabilityFeedbackSignal, ...] = ()

    def validated(self) -> "RankingProfile":
        if isinstance(self.version, bool) or not isinstance(self.version, int) or self.version != 1:
            raise ValueError("unsupported ranking profile version")
        if not isinstance(self.feedback, tuple) or any(not isinstance(x, CapabilityFeedbackSignal) for x in self.feedback):
            raise ValueError("ranking feedback must be a tuple of capability feedback signals")
        normalized = tuple(x.validated() for x in self.feedback)
        ids = [x.capability_id.casefold() for x in normalized]
        if len(ids) != len(set(ids)):
            raise ValueError("ranking profile cannot repeat capability ids")
        return RankingProfile(1, tuple(sorted(normalized, key=lambda x: x.capability_id.casefold())))


@dataclass(frozen=True, slots=True)
class SelectionCandidate:
    descriptor: CapabilityDescriptor
    score: int
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ExcludedCandidate:
    capability_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class SelectionResult:
    snapshot_id: str
    candidates: tuple[SelectionCandidate, ...]
    excluded: tuple[ExcludedCandidate, ...]
    inventory_complete: bool
