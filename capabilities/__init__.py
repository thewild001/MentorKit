"""MentorKit capability discovery, selection, resolution, and execution contracts."""
from .discovery import CapabilitySource, DiscoveryProvider, StaticCapabilitySource
from .catalog import DirectoryCapabilitySource
from .runtime import CapabilityRuntimeAdapter, OpenCodeCapabilityBridge
from .mcp import CapabilityMCPServer
from .models import (
    CapabilityDescriptor, DependencySpec, EntrypointRef, InputSpec, validate_capability_output,
    DiagnosticCode, DiscoveryDiagnostic, DiscoveryResult,
    DiscoveryStatus, ExcludedCandidate, InventorySnapshot, SelectionCandidate,
    SelectionRequest, SelectionResult, CapabilityFeedbackSignal, RankingProfile,
)
from .selection import CapabilitySelector
from .resolution import (
    CapabilityResolver, ResolutionCode, ResolutionFailure, ResolutionPlan,
    ResolutionResult, ResolvedCapability, ResolvedEntrypoint,
    TrustedEntrypointRegistry, compute_plan_digest,
)

import importlib

_EXECUTION_EXPORTS = {
    "AdapterOutcome", "AuthorizationDecision", "CapabilityExecutor", "ExecutionAdapter",
    "ExecutionFailure", "ExecutionFailureCode", "ExecutionResult", "ExecutionScope",
    "ExecutionStatus", "ExecutionStepResult", "HMACAuthorizationAuthority",
    "HMACAuthorizationVerifier", "RecordingExecutionAdapter",
}
_EVIDENCE_EXPORTS = {
    "EvidenceIntegrityError", "EvidenceReceipt", "FeedbackReceipt", "SQLiteEvidenceStore",
}
_LIFECYCLE_EXPORTS = {
    "CancellationToken", "CapabilityLifecycleExecutor", "ExecutionContext",
    "LifecycleAdapter", "LifecycleAdapterOutcome", "LifecycleEvent",
    "LifecycleExecutionResult", "LifecycleFailureCode", "LifecycleState", "RetryPolicy",
}


def __getattr__(name: str):
    """Load privileged execution code only when a host explicitly requests it."""
    if name in _EXECUTION_EXPORTS:
        module = importlib.import_module(".execution", __name__)
        return getattr(module, name)
    if name in _EVIDENCE_EXPORTS:
        module = importlib.import_module(".evidence", __name__)
        return getattr(module, name)
    if name in _LIFECYCLE_EXPORTS:
        module = importlib.import_module(".lifecycle", __name__)
        return getattr(module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "CapabilityDescriptor", "validate_capability_output", "CapabilityResolver", "CapabilitySelector", "CapabilitySource",
    "DirectoryCapabilitySource", "CapabilityRuntimeAdapter", "OpenCodeCapabilityBridge", "CapabilityMCPServer",
    "DependencySpec", "EntrypointRef", "InputSpec", "ResolutionCode",
    "ResolutionFailure", "ResolutionPlan", "ResolutionResult",
    "ResolvedCapability", "ResolvedEntrypoint", "TrustedEntrypointRegistry",
    "compute_plan_digest", "DiagnosticCode", "DiscoveryDiagnostic", "DiscoveryProvider",
    "DiscoveryResult", "DiscoveryStatus", "ExcludedCandidate", "InventorySnapshot",
    "SelectionCandidate", "SelectionRequest", "SelectionResult", "CapabilityFeedbackSignal", "RankingProfile", "StaticCapabilitySource",
    "AdapterOutcome", "AuthorizationDecision", "CapabilityExecutor", "ExecutionAdapter", "ExecutionFailure",
    "ExecutionFailureCode", "ExecutionResult", "ExecutionScope", "ExecutionStatus",
    "ExecutionStepResult", "HMACAuthorizationAuthority", "HMACAuthorizationVerifier",
    "RecordingExecutionAdapter",
    "CancellationToken", "CapabilityLifecycleExecutor", "ExecutionContext",
    "LifecycleAdapter", "LifecycleAdapterOutcome", "LifecycleEvent",
    "LifecycleExecutionResult", "LifecycleFailureCode", "LifecycleState", "RetryPolicy",
    "EvidenceIntegrityError", "EvidenceReceipt", "FeedbackReceipt", "SQLiteEvidenceStore",
]
