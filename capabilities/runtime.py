"""Runtime-neutral, read-only facade for agent runtime integrations."""
from __future__ import annotations

import json
import platform as host_platform
from typing import Any, Mapping, Protocol, runtime_checkable

from .discovery import CapabilitySource, DiscoveryProvider
from .models import SelectionRequest
from .resolution import CapabilityResolver, TrustedEntrypointRegistry
from .selection import CapabilitySelector


def _bounded_text(value: object, field: str, *, maximum: int = 256) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f"{field} must be a non-empty string of at most {maximum} characters")
    return value.strip()


def _string_list(value: object, field: str, *, maximum_items: int = 50) -> tuple[str, ...]:
    if not isinstance(value, list) or len(value) > maximum_items:
        raise ValueError(f"{field} must be a list with at most {maximum_items} items")
    result = []
    for item in value:
        result.append(_bounded_text(item, field, maximum=128).casefold())
    if len(set(result)) != len(result):
        raise ValueError(f"{field} cannot contain duplicates")
    return tuple(result)


def _descriptor_view(descriptor: object) -> dict[str, Any]:
    # Deliberately omit metadata, defaults, and arbitrary descriptor payloads.
    return {
        "id": descriptor.id,
        "name": descriptor.name,
        "version": descriptor.version,
        "description": descriptor.description,
        "source": descriptor.source,
        "kind": descriptor.kind,
        "tags": list(descriptor.tags),
        "runtimes": list(descriptor.runtimes),
        "platforms": list(descriptor.platforms),
        "required_inputs": list(descriptor.required_inputs),
        "inputs": [
            {
                "name": item.name,
                "type": item.value_type,
                "required": item.required,
                "enum": list(item.enum),
                "minimum": item.minimum,
                "maximum": item.maximum,
                "min_length": item.min_length,
                "max_length": item.max_length,
            }
            for item in descriptor.inputs
        ],
        "dependencies": [
            {"id": item.capability_id, "version": item.version_constraint}
            for item in descriptor.dependencies
        ],
        "entrypoint": (
            {"adapter": descriptor.entrypoint.adapter, "key": descriptor.entrypoint.key}
            if descriptor.entrypoint else None
        ),
        "permissions": list(descriptor.permissions),
        "effects": list(descriptor.effects),
        "idempotent": descriptor.idempotent,
        "outputs": dict(descriptor.outputs),
    }


@runtime_checkable
class CapabilityRuntimeAdapter(Protocol):
    """Transport-independent read-only adapter contract for agent runtimes."""

    def discover(self) -> dict[str, Any]: ...

    def select(self, arguments: Mapping[str, Any]) -> dict[str, Any]: ...

    def resolve(self, arguments: Mapping[str, Any]) -> dict[str, Any]: ...


class OpenCodeCapabilityBridge:
    """Read-only discovery/selection/resolution facade for OpenCode.

    No executor, authorization authority, evidence store, or arbitrary handler
    registry is accepted by this class. Execution is intentionally not exposed.
    """

    MAX_SNAPSHOTS = 16
    MAX_INPUT_BYTES = 16 * 1024

    def __init__(
        self,
        sources: tuple[CapabilitySource, ...] | list[CapabilitySource],
        *,
        entrypoints: TrustedEntrypointRegistry,
    ):
        if not isinstance(entrypoints, TrustedEntrypointRegistry):
            raise ValueError("an explicit trusted entrypoint registry is required")
        self._sources = tuple(sources)
        self._entrypoints = entrypoints
        self._snapshots: dict[str, object] = {}

    def discover(self) -> dict[str, Any]:
        result = DiscoveryProvider(self._sources).discover()
        inventory = result.inventory
        self._snapshots[inventory.snapshot_id] = inventory
        while len(self._snapshots) > self.MAX_SNAPSHOTS:
            self._snapshots.pop(next(iter(self._snapshots)))
        return {
            "snapshot_id": inventory.snapshot_id,
            "status": inventory.status.value,
            "complete": inventory.complete,
            "sources": list(inventory.sources),
            "capabilities": [_descriptor_view(item) for item in inventory.descriptors],
            "diagnostics": [
                {
                    "code": item.code.value,
                    "source_id": item.source_id,
                    "capability_id": item.capability_id,
                    "message": item.message,
                }
                for item in inventory.diagnostics
            ],
        }

    def select(self, arguments: Mapping[str, Any]) -> dict[str, Any]:
        if not isinstance(arguments, Mapping):
            raise ValueError("arguments must be an object")
        inventory = self._inventory(arguments.get("snapshot_id"))
        allowed = {"snapshot_id", "query", "kind", "repository",
                   "available_inputs", "preferred_tags", "max_results"}
        if set(arguments) - allowed:
            raise ValueError("selection contains unsupported fields")
        query = _bounded_text(arguments.get("query"), "query", maximum=512)
        optional = {}
        for field in ("kind", "repository"):
            value = arguments.get(field)
            optional[field] = None if value is None else _bounded_text(value, field, maximum=128)
        available = _string_list(arguments.get("available_inputs", []), "available_inputs")
        preferred = _string_list(arguments.get("preferred_tags", []), "preferred_tags", maximum_items=30)
        limit = arguments.get("max_results", 10)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
            raise ValueError("max_results must be an integer between 1 and 20")
        request = SelectionRequest(
            query=query,
            kind=optional["kind"],
            runtime="opencode",
            platform={"darwin": "macos"}.get(host_platform.system().casefold(), host_platform.system().casefold()),
            repository=optional["repository"],
            available_inputs=available,
            max_results=limit,
            preferred_tags=preferred,
        )
        result = CapabilitySelector().select(inventory, request)
        return {
            "snapshot_id": result.snapshot_id,
            "inventory_complete": result.inventory_complete,
            "candidates": [
                {
                    "descriptor": _descriptor_view(item.descriptor),
                    "score": item.score,
                    "reasons": list(item.reasons),
                }
                for item in result.candidates
            ],
            "excluded": [
                {"capability_id": item.capability_id, "reason": item.reason}
                for item in result.excluded
            ],
        }

    def resolve(self, arguments: Mapping[str, Any]) -> dict[str, Any]:
        if not isinstance(arguments, Mapping):
            raise ValueError("arguments must be an object")
        allowed = {"snapshot_id", "capability_id", "inputs", "inputs_by_capability"}
        if set(arguments) - allowed:
            raise ValueError("resolution contains unsupported fields")
        inventory = self._inventory(arguments.get("snapshot_id"))
        capability_id = _bounded_text(arguments.get("capability_id"), "capability_id")
        if "inputs_by_capability" in arguments and "inputs" in arguments:
            raise ValueError("use inputs or inputs_by_capability, not both")
        if "inputs_by_capability" in arguments:
            inputs_by_capability = arguments["inputs_by_capability"]
            if not isinstance(inputs_by_capability, dict) or len(inputs_by_capability) > 16:
                raise ValueError("inputs_by_capability must be an object with at most 16 capabilities")
            if any(not isinstance(key, str) or not isinstance(value, dict) or len(value) > 32
                   for key, value in inputs_by_capability.items()):
                raise ValueError("each capability input must be an object with at most 32 fields")
        else:
            inputs = arguments.get("inputs", {})
            if not isinstance(inputs, dict) or len(inputs) > 32:
                raise ValueError("inputs must be an object with at most 32 fields")
            inputs_by_capability = {capability_id: inputs}
        try:
            encoded = json.dumps(inputs_by_capability, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ValueError("inputs must contain JSON scalar values") from exc
        if len(encoded) > self.MAX_INPUT_BYTES:
            raise ValueError("inputs exceed the maximum payload size")
        selected = next((item for item in inventory.descriptors if item.id == capability_id), None)
        if selected is None:
            return {"success": False, "failure": {"code": "CAPABILITY_NOT_FOUND",
                    "message": "capability is absent from the requested inventory snapshot"}}
        result = CapabilityResolver().resolve(
            inventory,
            selected,
            inputs_by_capability=inputs_by_capability,
            entrypoints=self._entrypoints,
        )
        if not result.success:
            return {"success": False, "failure": {
                "code": result.failure.code.value,
                "message": result.failure.message,
                "capability_id": result.failure.capability_id,
            }}
        plan = result.plan
        return {
            "success": True,
            "plan_id": plan.plan_id,
            "snapshot_id": plan.snapshot_id,
            "root_id": plan.root_id,
            "root_version": plan.root_version,
            "steps": [
                {
                    "capability_id": step.capability_id,
                    "version": step.version,
                    "adapter": step.entrypoint.adapter,
                    "entrypoint_key": step.entrypoint.key,
                    "input_names": [name for name, _ in step.inputs],
                    "dependencies": list(step.dependencies),
                    "permissions": list(step.permissions),
                    "effects": list(step.effects),
                    "idempotent": step.idempotent,
                    "outputs": dict(step.outputs),
                }
                for step in plan.steps
            ],
            "authorized": False,
            "executable": False,
            "message": "Resolution only. No authorization was granted and no capability was executed.",
        }

    def _inventory(self, snapshot_id: object):
        key = _bounded_text(snapshot_id, "snapshot_id", maximum=64)
        inventory = self._snapshots.get(key)
        if inventory is None:
            raise ValueError("unknown or expired inventory snapshot; discover again")
        return inventory
