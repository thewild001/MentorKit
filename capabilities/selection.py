"""Deterministic, side-effect-free capability selection."""
from __future__ import annotations

import re

from .models import (
    ExcludedCandidate, InventorySnapshot, SelectionCandidate, SelectionRequest,
    SelectionResult, RankingProfile,
)


def _tokens(value: str) -> set[str]:
    return {token for token in re.findall(r"[^\W_][\w./:-]*", value.casefold(), flags=re.UNICODE) if token}


class CapabilitySelector:
    """Applies hard eligibility filters before deterministic relevance ranking."""

    VERSION = "2"

    def select(
        self, inventory: InventorySnapshot, request: SelectionRequest,
        *, ranking_profile: RankingProfile | None = None,
    ) -> SelectionResult:
        if not isinstance(inventory, InventorySnapshot):
            raise ValueError("inventory must be an InventorySnapshot")
        normalized = request.validated()
        query_tokens = _tokens(normalized.query)
        available_inputs = set(normalized.available_inputs)
        preferred_tags = set(normalized.preferred_tags)
        if ranking_profile is not None and not isinstance(ranking_profile, RankingProfile):
            raise ValueError("ranking_profile must be a RankingProfile or None")
        profile = ranking_profile.validated() if ranking_profile is not None else RankingProfile()
        feedback_by_id = {item.capability_id.casefold(): item for item in profile.feedback}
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
            lexical_score = len(matched) * 100
            tag_matches = sorted(preferred_tags.intersection(descriptor.tags))
            context_bonus = min(30, len(tag_matches) * 10)
            signal = feedback_by_id.get(descriptor.id.casefold())
            feedback_adjustment = 0
            if signal is not None:
                numerator = signal.useful - signal.incorrect - signal.incomplete - (2 * signal.unsafe)
                denominator = 4 + signal.useful + signal.incorrect + signal.incomplete + signal.unsafe
                feedback_adjustment = min(20, (20 * abs(numerator)) // denominator)
                if numerator < 0:
                    feedback_adjustment = -feedback_adjustment
            score = lexical_score + context_bonus + feedback_adjustment
            reasons = [f"matched terms (+{lexical_score}): {', '.join(sorted(matched))}"]
            if tag_matches:
                reasons.append(f"preferred tags (+{context_bonus}): {', '.join(tag_matches)}")
            if signal is not None and any((signal.useful, signal.incorrect, signal.incomplete, signal.unsafe)):
                reasons.append(f"verified feedback ({feedback_adjustment:+d}; useful={signal.useful}, incorrect={signal.incorrect}, incomplete={signal.incomplete}, unsafe={signal.unsafe})")
            candidates.append(SelectionCandidate(descriptor, score, tuple(reasons)))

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
