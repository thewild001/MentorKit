"""Read-only aggregation of explicitly configured capability sources."""
from __future__ import annotations

from typing import Iterable, Mapping, Protocol, Any
import hashlib
import json

from .models import (
    CapabilityDescriptor, DiagnosticCode, DiscoveryDiagnostic, DiscoveryResult,
    DiscoveryStatus, InventorySnapshot,
)


class CapabilitySource(Protocol):
    @property
    def source_id(self) -> str: ...

    def list_descriptors(self) -> Iterable[Mapping[str, Any]]: ...


class StaticCapabilitySource:
    """Small in-process source useful for repository adapters and tests."""

    def __init__(self, source_id: str, descriptors: Iterable[Mapping[str, Any]]):
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("source_id must be a non-empty string")
        self._source_id = source_id.strip()
        self._descriptors = tuple(descriptors)

    @property
    def source_id(self) -> str:
        return self._source_id

    def list_descriptors(self) -> tuple[Mapping[str, Any], ...]:
        return self._descriptors


class DiscoveryProvider:
    """Builds an immutable inventory; never invokes descriptor entrypoints."""

    def __init__(self, sources: Iterable[CapabilitySource]):
        self._sources = tuple(sources)
        ids = [source.source_id for source in self._sources]
        if any(not isinstance(x, str) or not x.strip() for x in ids):
            raise ValueError("every source must expose a non-empty source_id")
        if len(ids) != len(set(ids)):
            raise ValueError("source_id values must be unique")

    def discover(self) -> DiscoveryResult:
        accepted: dict[str, list[CapabilityDescriptor]] = {}
        diagnostics: list[DiscoveryDiagnostic] = []
        source_ids: list[str] = []
        failed_sources = 0

        for source in sorted(self._sources, key=lambda item: item.source_id):
            source_id = source.source_id
            source_ids.append(source_id)
            try:
                raw_descriptors = tuple(source.list_descriptors())
            except Exception as exc:  # source is an untrusted boundary
                failed_sources += 1
                diagnostics.append(DiscoveryDiagnostic(
                    DiagnosticCode.SOURCE_UNAVAILABLE, source_id,
                    f"source failed: {type(exc).__name__}",
                ))
                continue
            for index, raw in enumerate(raw_descriptors):
                try:
                    descriptor = CapabilityDescriptor.from_mapping(raw, source_id=source_id)
                    accepted.setdefault(descriptor.id, []).append(descriptor)
                except (TypeError, ValueError) as exc:
                    diagnostics.append(DiscoveryDiagnostic(
                        DiagnosticCode.INVALID_DESCRIPTOR, source_id,
                        f"descriptor at index {index} rejected: {exc}",
                    ))

        descriptors: list[CapabilityDescriptor] = []
        for capability_id in sorted(accepted):
            entries = accepted[capability_id]
            # Identical records from multiple sources are safe to collapse only if
            # their full normalized content (including provenance) is identical.
            fingerprints = {entry.fingerprint() for entry in entries}
            if len(fingerprints) > 1:
                diagnostics.append(DiscoveryDiagnostic(
                    DiagnosticCode.IDENTITY_CONFLICT, ",".join(sorted({e.source for e in entries})),
                    "multiple non-identical descriptors claim the same identity",
                    capability_id,
                ))
                continue
            descriptors.append(sorted(entries, key=lambda d: (d.source, d.version))[0])

        if not self._sources or failed_sources == len(self._sources):
            status = DiscoveryStatus.UNAVAILABLE
        elif failed_sources or diagnostics:
            status = DiscoveryStatus.PARTIAL
        else:
            status = DiscoveryStatus.SUCCESS

        snapshot_payload = {
            "sources": source_ids,
            "descriptors": [(d.id, d.version, d.fingerprint()) for d in descriptors],
            "diagnostics": [(d.code.value, d.source_id, d.capability_id, d.message) for d in diagnostics],
            "status": status.value,
        }
        snapshot_id = hashlib.sha256(
            json.dumps(snapshot_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        inventory = InventorySnapshot(
            snapshot_id=snapshot_id,
            descriptors=tuple(descriptors),
            sources=tuple(source_ids),
            status=status,
            diagnostics=tuple(diagnostics),
        )
        return DiscoveryResult(inventory=inventory)
