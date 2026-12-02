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
from .execution import (
    AdapterOutcome, AuthorizationDecision, CapabilityExecutor, ExecutionAdapter, ExecutionFailure,
    ExecutionFailureCode, ExecutionResult, ExecutionScope, ExecutionStatus,
    ExecutionStepResult, HMACAuthorizationAuthority, HMACAuthorizationVerifier,
    RecordingExecutionAdapter,
)
from .evidence import (
    EvidenceIntegrityError, EvidenceReceipt, FeedbackReceipt, SQLiteEvidenceStore,
)
from .lifecycle import (
    CancellationToken, CapabilityLifecycleExecutor, ExecutionContext,
    LifecycleAdapter, LifecycleAdapterOutcome, LifecycleEvent,
    LifecycleExecutionResult, LifecycleFailureCode, LifecycleState, RetryPolicy,
)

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
