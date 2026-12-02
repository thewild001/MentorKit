# Capability discovery, selection, and resolution

This package implements Phases 1 and 2 of [the capability-system contract](CONTRACT.md). It is runtime-neutral, uses only the Python standard library, and remains read-only. It is source-repository code and is not yet wired into the bootstrap installer or any agent runtime.

## Current boundary

Implemented:
- immutable descriptor, request, result, and resolution-plan models;
- explicit capability sources, provenance, and immutable inventory snapshots;
- visible invalid-descriptor and source-failure diagnostics;
- partial/unavailable inventory states and duplicate-identity conflict handling;
- deterministic hard eligibility filters and relevance ranking;
- strict dependency declarations and stable version-constraint evaluation;
- dependency-graph resolution with cycle detection and stable topological ordering;
- typed scalar input validation, defaults, enumerations, and bounds;
- trusted adapter/key entrypoint allowlisting;
- immutable, traceable invocation plans with permissions and effects preserved.

Not implemented:
- authorization decisions or permission grants;
- execution adapters or invocation;
- dependency installation or network resolution;
- timeout, cancellation, retry, lifecycle, or idempotency management;
- result validation, persistence, or feedback learning;
- automatic scanning of the skills registry or agent runtime directories.

Discovery, selection, and resolution never invoke entrypoints, install dependencies, mutate the repository, access credentials, or authorize work.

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
- `permissions` and `effects`: declarative strings, never grants.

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

## Selection semantics

Hard filters run before ranking: kind, runtime, platform, repository, and required-input availability. Relevance counts normalized Unicode query tokens shared with the descriptor identity, name, description, and tags. Ordering is deterministic: descending score, then identity, version, and source. This is a lexical baseline, not semantic/LLM ranking.

`max_results` must be an integer from 1 through 100; booleans and numeric strings are rejected.

## API

- Discovery: `CapabilitySource`, `StaticCapabilitySource`, `DiscoveryProvider`.
- Selection: `CapabilitySelector`, `SelectionRequest`, `SelectionResult`.
- Resolution: `CapabilityResolver`, `ResolutionResult`, `ResolutionPlan`.
- Entrypoints: `EntrypointRef`, `TrustedEntrypointRegistry`, `ResolvedEntrypoint`.
- Declarations: `CapabilityDescriptor`, `DependencySpec`, `InputSpec`.

Use the canonical skill registry for skills. This package does not create or maintain a second skills catalog.
