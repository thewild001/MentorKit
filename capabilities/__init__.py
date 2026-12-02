"""MentorKit capability discovery, selection, and resolution (Phases 1-2)."""
from .discovery import CapabilitySource, DiscoveryProvider, StaticCapabilitySource
from .models import (
    CapabilityDescriptor, DependencySpec, EntrypointRef, InputSpec,
    DiagnosticCode, DiscoveryDiagnostic, DiscoveryResult,
    DiscoveryStatus, ExcludedCandidate, InventorySnapshot, SelectionCandidate,
    SelectionRequest, SelectionResult,
)
from .selection import CapabilitySelector
from .resolution import (
    CapabilityResolver, ResolutionCode, ResolutionFailure, ResolutionPlan,
    ResolutionResult, ResolvedCapability, ResolvedEntrypoint,
    TrustedEntrypointRegistry,
)

__all__ = [
    "CapabilityDescriptor", "CapabilityResolver", "CapabilitySelector", "CapabilitySource",
    "DependencySpec", "EntrypointRef", "InputSpec", "ResolutionCode",
    "ResolutionFailure", "ResolutionPlan", "ResolutionResult",
    "ResolvedCapability", "ResolvedEntrypoint", "TrustedEntrypointRegistry",
    "DiagnosticCode", "DiscoveryDiagnostic", "DiscoveryProvider",
    "DiscoveryResult", "DiscoveryStatus", "ExcludedCandidate",
    "InventorySnapshot", "SelectionCandidate", "SelectionRequest",
    "SelectionResult", "StaticCapabilitySource",
]
