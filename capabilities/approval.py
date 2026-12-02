"""Versioned, runtime-neutral contracts for a trusted approval surface.

These contracts describe what a host broker may present to a human. They do
not establish approval provenance, sign decisions, or authorize execution.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Protocol


_DIGEST = re.compile(r"[0-9a-f]{64}\Z")


@dataclass(frozen=True, slots=True)
class InputDisclosure:
    """Metadata safe to display; raw input values are deliberately absent."""

    name: str
    value_type: str
    length: int
    fingerprint: str

    def __post_init__(self) -> None:
        _bounded_text("input name", self.name, 128)
        _bounded_text("input type", self.value_type, 32)
        if isinstance(self.length, bool) or not isinstance(self.length, int) or not 0 <= self.length <= 2**31 - 1:
            raise ValueError("input length must be a bounded non-negative integer")
        if not isinstance(self.fingerprint, str) or not re.fullmatch(r"[0-9a-f]{12,64}", self.fingerprint):
            raise ValueError("input fingerprint must be a lowercase SHA-256 prefix")


@dataclass(frozen=True, slots=True)
class ApprovalScopeItem:
    capability_id: str
    name: str
    description: str
    source: str
    descriptor_fingerprint: str
    version: str
    adapter: str
    entrypoint_key: str
    permissions: tuple[str, ...]
    effects: tuple[str, ...]
    outputs: tuple[tuple[str, str], ...] = ()
    inputs: tuple[InputDisclosure, ...] = ()

    def __post_init__(self) -> None:
        for name, value, limit in (
            ("capability ID", self.capability_id, 192),
            ("capability name", self.name, 160),
            ("capability description", self.description, 512),
            ("capability source", self.source, 128),
            ("capability version", self.version, 64),
            ("adapter", self.adapter, 128),
            ("entrypoint key", self.entrypoint_key, 128),
        ):
            _bounded_text(name, value, limit)
        if not isinstance(self.descriptor_fingerprint, str) or not _DIGEST.fullmatch(self.descriptor_fingerprint):
            raise ValueError("descriptor fingerprint must be a lowercase SHA-256 digest")
        for name, values in (("permissions", self.permissions), ("effects", self.effects)):
            if not isinstance(values, tuple) or len(values) > 64:
                raise ValueError(f"{name} must be a bounded tuple")
            for value in values:
                _bounded_text(name, value, 160)
        if not isinstance(self.outputs, tuple) or len(self.outputs) > 64:
            raise ValueError("outputs must be a bounded tuple")
        for item in self.outputs:
            if (not isinstance(item, tuple) or len(item) != 2
                    or not all(isinstance(part, str) and part.strip() for part in item)):
                raise ValueError("outputs must contain name/type string pairs")
            _bounded_text("output name", item[0], 64)
            _bounded_text("output type", item[1], 32)
        if not isinstance(self.inputs, tuple) or len(self.inputs) > 64:
            raise ValueError("inputs must be a bounded tuple")
        if any(not isinstance(item, InputDisclosure) for item in self.inputs):
            raise ValueError("inputs must contain InputDisclosure values")


@dataclass(frozen=True, slots=True)
class ApprovalRequest:
    """Immutable display request constructed by a trusted host broker."""

    schema_version: int
    request_id: str
    odd_reference: str
    principal: str
    policy_version: str
    expires_at: int
    plan_digest: str
    scope: tuple[ApprovalScopeItem, ...]
    odd_summary: str = ""

    SCHEMA_VERSION = 1

    def __post_init__(self) -> None:
        if (isinstance(self.schema_version, bool) or not isinstance(self.schema_version, int)
                or self.schema_version != self.SCHEMA_VERSION):
            raise ValueError("unsupported approval request schema version")
        _bounded_text("request ID", self.request_id, 128)
        _bounded_text("ODD reference", self.odd_reference, 256)
        _bounded_text("principal", self.principal, 256)
        _bounded_text("policy version", self.policy_version, 128)
        if isinstance(self.expires_at, bool) or not isinstance(self.expires_at, int) or self.expires_at <= 0:
            raise ValueError("expires_at must be a positive Unix timestamp")
        if not isinstance(self.plan_digest, str) or not _DIGEST.fullmatch(self.plan_digest):
            raise ValueError("plan digest must be a lowercase SHA-256 digest")
        if not isinstance(self.scope, tuple) or not 1 <= len(self.scope) <= 128:
            raise ValueError("approval scope must contain between 1 and 128 items")
        if any(not isinstance(item, ApprovalScopeItem) for item in self.scope):
            raise ValueError("approval scope contains an invalid item")
        if not isinstance(self.odd_summary, str) or len(self.odd_summary) > 512:
            raise ValueError("ODD summary must be a string of at most 512 characters")
        if self.odd_summary:
            _bounded_text("ODD summary", self.odd_summary, 512)
        if self.odd_summary:
            _bounded_text("ODD summary", self.odd_summary, 512)


@dataclass(frozen=True, slots=True)
class ApprovalOutcome:
    """Untrusted UI response bound to the request; broker validation is still required."""

    request_id: str
    plan_digest: str
    approved: bool
    reason: str

    def __post_init__(self) -> None:
        _bounded_text("outcome request ID", self.request_id, 128)
        if not isinstance(self.plan_digest, str) or not _DIGEST.fullmatch(self.plan_digest):
            raise ValueError("outcome plan digest must be a lowercase SHA-256 digest")
        if not isinstance(self.approved, bool):
            raise ValueError("approved must be a boolean")
        _bounded_text("outcome reason", self.reason, 160)


class ApprovalSurface(Protocol):
    """Presentation port implemented by trusted host-side interaction adapters."""

    def request_approval(self, request: ApprovalRequest) -> ApprovalOutcome:
        ...


def _bounded_text(label: str, value: str, limit: int) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{label} must be a non-empty string of at most {limit} characters")
