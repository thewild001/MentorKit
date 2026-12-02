# Capability discovery, selection, resolution, authorized execution, and lifecycle

This package implements Phases 1–4 of [the capability-system contract](CONTRACT.md). It is runtime-neutral and uses only the Python standard library. The execution and lifecycle interfaces are available to explicitly integrated callers but are not wired into the bootstrap installer or any agent runtime.

## Current boundary

Implemented:
- immutable descriptor, request, result, and resolution-plan models, including an explicit `idempotent` declaration (false by default);
- explicit capability sources, provenance, and immutable inventory snapshots;
- visible invalid-descriptor and source-failure diagnostics;
- partial/unavailable inventory states and duplicate-identity conflict handling;
- deterministic hard eligibility filters and relevance ranking;
- strict dependency declarations and stable version-constraint evaluation;
- dependency-graph resolution with cycle detection and stable topological ordering;
- typed scalar input validation, defaults, enumerations, and bounds;
- trusted adapter/key entrypoint allowlisting;
- immutable, traceable invocation plans with permissions, effects, and idempotency semantics preserved;\n- canonical plan integrity digests;\n- HMAC-authenticated, plan-scoped authorization decisions issued through an explicit trusted ODD/policy boundary;\n- one-time in-process authorization consumption and replay rejection;\n- a narrow execution adapter protocol, structured outcomes, and a side-effect-free recording adapter;\n- an explicit lifecycle state machine with cooperative cancellation and monotonic deadlines;\n- bounded retries gated by retryable outcomes, descriptor idempotency, and adapter idempotency support;\n- immutable lifecycle events with sensitive values and adapter-provided summaries excluded.

Not implemented:
- authorization decisions or permission grants;
- execution adapters or invocation;
- dependency installation or network resolution;
- hard preemption of non-cooperative adapters;\n- durable cross-process replay or idempotency storage;\n- rollback or exactly-once effect guarantees;
- result validation, persistence, or feedback learning;
- automatic scanning of the skills registry or agent runtime directories.

Discovery, selection, and resolution never invoke entrypoints, install dependencies, mutate the repository, access credentials, or authorize work. Execution requires a valid signed decision bound to the exact plan digest and complete ordered scope. The signing authority must be held only by trusted ODD/policy integration; creating a resolved plan never grants permission.

## Minimal example

```python
from capabilities import (
    CapabilityResolver,
    DiscoveryProvider,
    SelectionRequest,
    StaticCapabilitySource,
    TrustedEntrypointRegistry,
    CapabilitySelector,
)

source = StaticCapabilitySource("project-catalog", [
    {
        "id": "project:review",
        "name": "Code review",
        "version": "1.0.0",
        "description": "Review code changes and identify defects",
        "kind": "workflow",
        "tags": ["review", "quality"],
        "inputs": [{"name": "diff", "type": "string", "required": True}],
        "entrypoint": {"adapter": "review-adapter", "key": "review"},
        "permissions": ["repository.read"],
        "effects": ["read-only"],
    }
])

inventory = DiscoveryProvider([source]).discover().inventory
selection = CapabilitySelector().select(
    inventory,
    SelectionRequest(query="review quality", available_inputs=("diff",)),
)
selected = selection.candidates[0].descriptor

resolution = CapabilityResolver().resolve(
    inventory,
    selected,
    inputs_by_capability={"project:review": {"diff": "diff --git ..."}},
    entrypoints=TrustedEntrypointRegistry({"review-adapter": ["review"]}),
)

if resolution.success:
    # A plan is a description, not an execution or authorization grant.
    print(resolution.plan.plan_id, resolution.plan.steps)
else:
    print(resolution.failure.code, resolution.failure.message)
```

## Source and descriptor contract

A source exposes a stable, non-empty `source_id` and `list_descriptors()`, returning descriptor mappings. Source exceptions are isolated; invalid descriptors and identity conflicts make the inventory partial.

Required descriptor fields are `id`, `name`, `version`, `description`, and `kind`. Optional declarations include:
- `dependencies`: `[{ "id": "namespace:name", "version": ">=1.0.0,<2.0.0" }]`;
- `inputs`: named scalar schemas with `type` (`string`, `integer`, `number`, `boolean`), `required`, `default`, `enum`, numeric `minimum`/`maximum`, and string `min_length`/`max_length`;
- `entrypoint`: `{ "adapter": "adapter-id", "key": "adapter-owned-key" }`;
- `permissions` and `effects`: declarative strings, never grants; `idempotent`: boolean, defaults to false and is a retry-safety declaration, never a grant.

Legacy `required_inputs` remains supported and is normalized as required string inputs when no typed schema for that name is supplied. A conflicting optional schema is rejected.

## Version constraints

Dependency versions use stable `MAJOR.MINOR.PATCH` values. Supported constraints are exact versions (for example `1.2.3` or `==1.2.3`), `>=`, `>`, `<=`, `<`, and comma-separated AND clauses (for example `>=1.2.0,<2.0.0`). OR clauses, wildcards, prereleases, implicit latest-version selection, and network lookup are intentionally unsupported.

## Resolution semantics

- Resolution requires a complete discovery inventory. A partial inventory cannot prove dependency closure.
- The selected descriptor must match the exact identity, version, source, and fingerprint in the pinned snapshot.
- Dependencies are resolved recursively; missing, ambiguous, incompatible, or cyclic graphs fail closed.
- Dependencies are ordered before dependents; diamond dependencies appear once.
- Input values are supplied explicitly by capability ID in `inputs_by_capability`. There is no implicit input propagation.
- Unknown inputs, missing required values, type mismatches, and violated constraints are structured failures. Booleans are not integers or numbers.
- Entrypoints resolve only when the declared adapter/key pair exists in the explicitly supplied `TrustedEntrypointRegistry`. The registry stores identifiers, not callables.
- The plan records snapshot identity, descriptor fingerprints, normalized immutable inputs, dependency order, permissions, effects, and resolver version.

## Execution, authorization, and lifecycle boundary

Phase 3 adds an explicit execution boundary. It does not provide a policy engine or connect to any agent runtime.

`HMACAuthorizationAuthority` is a privileged signing component. Trusted ODD/policy integration may call `issue()` only after making its own approval decision and supplying a policy version and approval reference. The resulting immutable decision binds:
- principal and policy/approval references;
- the canonical digest of the exact resolution plan, including normalized inputs;
- the exact ordered capability IDs, adapter/key entrypoints, permissions, and effects;
- issue/expiry timestamps, a unique decision ID, and a nonce.

`HMACAuthorizationVerifier` checks the signature, plan digest, exact scope, decision, and validity window, then consumes the decision ID/nonce once before the first adapter call. A missing, forged, denied, expired, future-dated, mismatched, or replayed decision fails closed. The HMAC key must be at least 32 bytes and must be provisioned out-of-band; never commit or log it.

Replay protection is process-local in this phase. It does not survive process restarts and is not shared across workers. A production multi-process deployment must provide a durable atomic replay store before relying on this guarantee across instances.

`CapabilityExecutor` preflights every adapter before consuming authorization, then invokes plan steps in their resolved dependency order. If a step fails, later steps are not invoked; earlier successful steps are reported as partial execution. There is no automatic rollback or retry. Adapter exceptions are suppressed from result diagnostics to avoid leaking secrets. Adapters are trusted code and must not return sensitive values in `AdapterOutcome.summary`.

`RecordingExecutionAdapter` records only entrypoint keys and input names. It performs no external effects and is intended for tests, not production execution.

Example (illustrative only; the authority must be owned by trusted ODD/policy code):

```python
from capabilities import (
    CapabilityExecutor, HMACAuthorizationAuthority, HMACAuthorizationVerifier,
    RecordingExecutionAdapter,
)

# Provision the same secret key securely to the trusted authority and verifier.
authority = HMACAuthorizationAuthority(secret_key)
verifier = HMACAuthorizationVerifier(secret_key)

# Call only after ODD policy has explicitly approved this exact plan.
decision = authority.issue(
    resolution.plan,
    principal="odd-policy",
    policy_version="2026-12",
    approval_reference="ODD-task-T7-approved",
)

result = CapabilityExecutor().execute(
    resolution.plan,
    decision,
    adapters={"review-adapter": RecordingExecutionAdapter()},
    verifier=verifier,
)
```

## Selection semantics

Hard filters run before ranking: kind, runtime, platform, repository, and required-input availability. Relevance counts normalized Unicode query tokens shared with the descriptor identity, name, description, and tags. Ordering is deterministic: descending score, then identity, version, and source. This is a lexical baseline, not semantic/LLM ranking.

`max_results` must be an integer from 1 through 100; booleans and numeric strings are rejected.

## API

- Discovery: `CapabilitySource`, `StaticCapabilitySource`, `DiscoveryProvider`.
- Selection: `CapabilitySelector`, `SelectionRequest`, `SelectionResult`.
- Resolution: `CapabilityResolver`, `ResolutionResult`, `ResolutionPlan`, `compute_plan_digest`.\n- Execution: `CapabilityExecutor`, `ExecutionAdapter`, `ExecutionResult`, `ExecutionFailure`, `RecordingExecutionAdapter`.\n- Authorization: `AuthorizationDecision`, `ExecutionScope`, `HMACAuthorizationAuthority`, `HMACAuthorizationVerifier`.
- Entrypoints: `EntrypointRef`, `TrustedEntrypointRegistry`, `ResolvedEntrypoint`.
- Declarations: `CapabilityDescriptor`, `DependencySpec`, `InputSpec`.

Use the canonical skill registry for skills. This package does not create or maintain a second skills catalog.
