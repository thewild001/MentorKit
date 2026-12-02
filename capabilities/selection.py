"""Deterministic, side-effect-free capability selection."""
from __future__ import annotations

import re

from .models import (
    ExcludedCandidate, InventorySnapshot, SelectionCandidate, SelectionRequest,
    SelectionResult,
)


def _tokens(value: str) -> set[str]:
    return {token for token in re.findall(r"[^\W_][\w./:-]*", value.casefold(), flags=re.UNICODE) if token}


class CapabilitySelector:
    """Applies hard eligibility filters before deterministic relevance ranking."""

    VERSION = "1"

    def select(self, inventory: InventorySnapshot, request: SelectionRequest) -> SelectionResult:
        if not isinstance(inventory, InventorySnapshot):
            raise ValueError("inventory must be an InventorySnapshot")
        normalized = request.validated()
        query_tokens = _tokens(normalized.query)
        available_inputs = set(normalized.available_inputs)
        candidates: list[SelectionCandidate] = []
        excluded: list[ExcludedCandidate] = []

        for descriptor in inventory.descriptors:
            reason = self._ineligibility(descriptor, normalized, available_inputs)
            if reason:
                excluded.append(ExcludedCandidate(descriptor.id, reason))
                continue
            searchable = " ".join((descriptor.id, descriptor.name, descriptor.description, *descriptor.tags))
            matched = query_tokens & _tokens(searchable)
            if not matched:
                excluded.append(ExcludedCandidate(descriptor.id, "no query-term overlap"))
                continue
            score = len(matched)
            reasons = (f"matched terms: {', '.join(sorted(matched))}",)
            candidates.append(SelectionCandidate(descriptor, score, reasons))

        candidates.sort(key=lambda item: (
            -item.score, item.descriptor.id.casefold(),
            item.descriptor.version.casefold(), item.descriptor.source.casefold(),
        ))
        excluded.sort(key=lambda item: (item.capability_id.casefold(), item.reason))
        return SelectionResult(
            snapshot_id=inventory.snapshot_id,
            candidates=tuple(candidates[:normalized.max_results]),
            excluded=tuple(excluded),
            inventory_complete=inventory.complete,
        )

    @staticmethod
    def _ineligibility(descriptor, request: SelectionRequest, available_inputs: set[str]) -> str | None:
        if request.kind and descriptor.kind != request.kind:
            return "kind mismatch"
        if request.runtime and descriptor.runtimes and request.runtime not in descriptor.runtimes:
            return "runtime unsupported"
        if request.platform and descriptor.platforms and request.platform not in descriptor.platforms:
            return "platform unsupported"
        if request.repository and descriptor.repositories and request.repository not in descriptor.repositories:
            return "repository out of scope"
        missing = sorted(set(descriptor.required_inputs) - available_inputs)
        if missing:
            return f"missing required inputs: {', '.join(missing)}"
        return None
