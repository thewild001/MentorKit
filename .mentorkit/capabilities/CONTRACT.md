# MentorKit Capability System Contract

## Status

**Status: Phases 1–7 provide the runtime-neutral capability system and a read-only OpenCode MCP bridge; Phase 8 provides the foreground host approval broker and durable ODD approval/replay records; Phase 9 integrates that broker with the executor using only the side-effect-free recording adapter. Real execution adapters, external invocation, and agent-facing execution remain disabled.**

This document defines the runtime-neutral contract for reusable capabilities in MentorKit. It is subordinate to [the ODD core contract](../odd/CONTRACT.md), consumes repository knowledge as defined by [the Codebase Knowledge Contract](../odd/knowledge/CONTRACT.md), and may use the optional skills catalog at [`.mentorkit/skills/REGISTRY.md`](../.mentorkit/skills/REGISTRY.md).

The contract is normative. Phase 1 implements descriptor validation, immutable inventory snapshots, source provenance, partial-failure reporting, identity-conflict handling, deterministic eligibility filtering, and stable relevance ordering. Phase 2 implements exact descriptor binding, dependency/version resolution, typed scalar input validation, trusted entrypoint-reference resolution, and immutable invocation plans. Phase 3 implements plan integrity verification, low-level HMAC-authenticated plan-scoped authorization primitives, one-time in-process decision consumption, a narrow execution-adapter protocol, structured outcomes, and a side-effect-free recording adapter. These primitives do not prove that ODD or a human approved the operation; caller-supplied principal and approval-reference fields are metadata only. Phase 4 adds an explicit execution state machine, cooperative cancellation and monotonic deadlines, bounded opt-in retries, and descriptor-bound idempotency declarations. Phase 5 binds flat scalar output contracts to descriptor fingerprints and plan digests, validates outputs before success, and provides opt-in SQLite evidence/feedback persistence with transactional append-only records, per-execution SHA-256 chains, correlation, redaction, and feedback provenance. A read-only OpenCode MCP bridge for discovery, selection, and resolution is implemented. Runtime execution adapters and distributed evidence/replay guarantees are not implemented.

## Authorization maturity and trusted boundary

The low-level `HMACAuthorizationAuthority` is now held by `CapabilityApprovalBroker`; its caller-supplied metadata is no longer used as proof of approval. The broker derives the principal from the OS, fixes the policy version, re-discovers a complete catalog, re-resolves the request, displays the exact scope, and persists an ODD approval event before issuing a short-lived HMAC decision. `DurableHMACAuthorizationVerifier` validates the exact plan and claims the decision ID/nonce atomically in SQLite. The signing key is ephemeral and broker-local. The OpenCode MCP process must not load or instantiate the authority, verifier, event ledger, or claim store. The package root defers privileged execution, lifecycle, and evidence modules through lazy exports.

The implemented host boundary is specified in [the authorization threat model and architecture decision](AUTHORIZATION-THREAT-MODEL.md), documented in the [capability guide](README.md), and tracked in [the ODD task](../odd/tasks/capability-trusted-authorization.md). The approval CLI remains approval-only; its grant is discarded when the process exits. Separately, the trusted broker API now offers a recording-only in-process path: it rejects every adapter namespace except `recording` before prompting, then passes the exact approved plan and grant to `CapabilityExecutor` with its broker-owned `RecordingExecutionAdapter` and durable verifier. The SQLite one-shot claim is committed before the adapter records entrypoint and input field names. This proves the broker-to-executor handoff but performs no external effect. No adapter injection, real adapter, CLI execution switch, or MCP execution tool is available. A resolved plan remains non-authorizing until the broker has recorded an explicit approval event.

## 1. Purpose and scope

A capability is a reusable, discoverable unit of engineering work that MentorKit can describe, evaluate, authorize, and invoke through one or more runtime adapters.

Examples may include code review, test generation, dependency analysis, documentation design, migration assistance, or repository-specific workflows.

The capability system provides a common control plane across supported agent runtimes. It does not replace ODD, the agent itself, native runtime tools, or the skills catalog.

### Goals

- Describe capabilities independently of a particular agent runtime.
- Discover available capabilities from explicit, inspectable sources.
- Select suitable capabilities deterministically from a request and repository context.
- Resolve capability references, versions, dependencies, and input contracts.
- Enforce explicit authorization before execution and external side effects.
- Expose execution outcomes and evidence in a traceable form.
- Permit incremental adoption without breaking existing ODD and skill workflows.

### Non-goals

- Building another autonomous agent or general-purpose workflow engine.
- Replacing ODD's authorization, classification, planning, or delivery semantics.
- Treating every skill, MCP server, plugin, shell command, or agent as automatically executable.
- Allowing an LLM to bypass deterministic eligibility checks or authorization.
- Requiring a central service, database, network connection, or one runtime.
- Executing arbitrary code merely because a capability was discovered.
- Introducing mandatory ceremony for SMALL ODD work.

## 2. Architectural position

ODD remains the orchestration and policy layer. The capability system is a service used by ODD when a reusable capability materially helps the authorized work.

```text
User intent
    |
    v
ODD: authorize scope, explore, classify, plan
    |
    v
Capability control plane
    |
    +--> Discover
    +--> Select
    +--> Resolve
    +--> Authorize execution (ODD / policy boundary)
    +--> Execute through an adapter
    +--> Validate and capture evidence
    +--> Learn from explicit, attributable feedback
    |
    v
ODD: verify, commit, review, deliver, close
```

The diagram describes responsibilities, not a mandatory sequence of tool calls. A task may skip capability discovery when no specialist capability is needed.

## 3. Fundamental invariants

1. **Repository-first:** observed repository state outranks stale indexes, memory, generated metadata, or model assumptions.
2. **ODD supremacy:** this system cannot redefine ODD lifecycle semantics or authorize work.
3. **Separation of concerns:** discovery, selection, resolution, authorization, execution, validation, and learning are distinct operations.
4. **No implicit execution:** discovery and selection are read-only and side-effect free.
5. **No implicit authorization:** selection, ranking, prior use, user intent to analyze, or a capability's own metadata never grants execution permission.
6. **Deterministic core:** eligibility filters and final selection must be reproducible for the same normalized inputs, inventory snapshot, policy, and selector version.
7. **Fail closed:** invalid contracts, unresolved identities, incompatible versions, missing required inputs, denied permissions, and ambiguous executable targets cannot proceed to execution.
8. **Least privilege:** capabilities declare required permissions and effects; adapters expose only the authority granted for the current operation.
9. **Traceability:** material decisions and execution outcomes identify their inputs, source, policy, and version.
10. **Runtime neutrality:** adapters may differ in mechanics, not in the meaning of the contract.
11. **Progressive enhancement:** unavailable optional providers degrade to supported alternatives or an explicit unavailable result; they do not fabricate success.
12. **Human control:** material scope changes and external side effects remain governed by ODD and the user's authorization.

## 4. Capability descriptor

A capability source publishes a descriptor. The descriptor is declarative metadata, not executable authority.

The canonical descriptor must define:

| Field | Meaning |
|---|---|
| `id` | Stable, namespaced identity; unique within the capability namespace. |
| `name` | Human-readable name. |
| `version` | Explicit capability version using a documented versioning scheme. |
| `description` | Concise purpose and intended outcome. |
| `source` | Origin and provenance: repository path, runtime provider, package, or remote catalog. |
| `kind` | Capability category, such as instruction, tool, workflow, or adapter. |
| `inputs` | Typed input schema, required fields, constraints, and defaults where safe. |
| `outputs` | Declared result shape and evidence produced. |
| `dependencies` | Other capability identities and compatible version constraints. |
| `permissions` | Required authority, including repository writes, shell, network, credentials, or external services. |
| `effects` | Declared side effects and their scope. |
| `idempotent` | Explicit declaration that repeating the same operation with the same idempotency key is safe; defaults to false and is not a permission grant. |
| `constraints` | Runtime, platform, repository, policy, and environment requirements. |
| `entrypoint` | Adapter-resolvable invocation reference; never an arbitrary implicit command. |
| `integrity` | Optional digest/signature or other source-integrity evidence where supported. |

Unknown optional metadata may be preserved for forward compatibility. Unknown required semantics must make the descriptor unsupported rather than guessed.

A descriptor must not contain secrets. Credentials are resolved by the runtime's approved secret mechanism and are never stored in discovery records or audit output.

For Phase 5, outputs is an optional mapping of field names to scalar types (string, integer, number, boolean). Every declared field is required; additional fields are rejected; values are never coerced. Nested objects, arrays, nullability, and arbitrary JSON Schema features are intentionally unsupported. The output schema participates in the descriptor fingerprint and resolved-plan digest. A successful adapter response must satisfy this schema before the lifecycle marks the step successful. When no output schema is declared, structured output is rejected.

Execution evidence is opt-in and requires a caller-supplied SQLite path. A single transaction stores the execution's ordered lifecycle events and terminal summary. Per-execution SHA-256 chains bind each record to its predecessor; sequence, count, and final hash are verified on read. SQLite triggers reject updates and deletes through the store database. This is tamper-evident local storage, not signed or externally anchored evidence: an actor able to rewrite the complete database can recompute its hashes. It provides no distributed consistency, remote backup, or cross-process authorization replay guarantee.

Evidence excludes raw inputs, credentials, signatures, nonces, idempotency keys, adapter summaries, exception text, and output payloads. Successful structured outputs contribute only a digest. Feedback is a separate append-only record requiring an existing execution, explicit actor, bounded category, and rationale. Rationale is caller-authored and must not contain secrets or sensitive payloads; the library bounds its length but does not claim semantic secret detection. Feedback is observational only and cannot mutate descriptors, trust, policy, permissions, ranking, or authorization.

## 5. Capability lifecycle

### 5.1 Discover

Find descriptors from explicitly configured sources and produce an inventory snapshot.

Discovery responsibilities:
- enumerate configured sources;
- parse and validate descriptors;
- preserve provenance and source freshness;
- identify duplicate identities and conflicts;
- report unavailable or malformed sources.

Discovery must not execute capability entrypoints, install dependencies, mutate the repository, or grant permissions.

Output: an immutable inventory snapshot plus diagnostics.

### 5.2 Select

Determine which discovered capabilities are eligible and relevant to a specific request.

Selection has two distinct parts:

1. **Eligibility filtering:** deterministic hard constraints such as availability, compatible version, runtime, platform, repository scope, required inputs, and policy restrictions.
2. **Ranking:** deterministic ordering among eligible candidates using declared relevance signals and a documented tie-breaker.

A candidate that fails a hard constraint cannot be rescued by a high relevance score.

The selector must:
- accept a normalized request and a specific inventory snapshot;
- validate all arguments and reject invalid values;
- produce stable ordering for identical inputs;
- enforce a positive, bounded result limit;
- avoid mutable cross-operation state;
- return reasons for inclusion and exclusion;
- distinguish no match from discovery failure and invalid request.

An LLM may propose search terms or explain results, but it cannot override eligibility filters, invent inventory entries, or silently alter deterministic ordering.

Output: ranked candidate references and an explanation; never an execution.

### 5.3 Resolve

Turn a selected reference into a fully specified, invocable capability.

Resolution responsibilities:
- verify the selected identity, version, source, and fingerprint against the exact inventory snapshot;
- resolve dependency references and supported version constraints;
- validate typed inputs, required values, defaults, enumerations, and declared bounds;
- resolve the entrypoint adapter/key reference through an explicitly trusted registry;
- detect dependency cycles, missing dependencies, and incompatible dependency graphs;
- produce an immutable, deterministic invocation plan with dependency order, normalized inputs, declared permissions, and effects.

The initial resolver supports stable `MAJOR.MINOR.PATCH` versions, exact constraints, `>=`, `>`, `<=`, `<`, and comma-separated AND clauses. Wildcards are unsupported. It does not support prereleases, OR clauses, implicit latest-version selection, or network lookup. Input schemas initially support scalar `string`, `integer`, `number`, and `boolean` values. Dependency inputs are supplied explicitly by capability identity; no implicit propagation is performed.

Resolution requires a complete inventory. A partial inventory cannot prove dependency closure and therefore fails closed. Entrypoints are adapter-owned identifiers, not shell commands, filesystem paths, URLs, or callables. The trusted registry stores only allowed adapter/key pairs.

Resolution must not authorize, install, execute, access credentials, or request broader permissions by itself. Any dependency acquisition with side effects requires a separate authorized operation. A plan is not an authorization grant.

Output: a resolved invocation plan or a structured resolution failure.

### 5.4 Authorize

Authorization is evaluated for the concrete invocation, not for the abstract capability name.

The authorization decision must bind at least:
- user-authorized ODD scope and intent;
- capability identity and exact version;
- normalized input or a safe input digest;
- requested permissions and declared effects;
- target repository/resource;
- relevant policy decision and expiry/operation boundary.

Authorization is not reusable across materially different operations, inputs, targets, or permission sets. A prior approval is not a blanket grant.

Denied, missing, expired, or ambiguous authorization prevents execution.

### 5.5 Execute

Execution is delegated to a runtime adapter through a narrow interface.

The adapter must:
- confirm the resolved identity/version and authorization binding;
- enforce granted permissions and declared effect boundaries;
- pass validated inputs without silently changing their meaning;
- support structured success, failure, timeout, and cancellation outcomes where the runtime permits;
- return output references and execution metadata;
- avoid reporting success when the underlying runtime cannot confirm it.

An adapter must not broaden permissions or scope. If the runtime cannot enforce a required boundary, the capability is unavailable for that operation.

### 5.6 Manage the execution lifecycle

Phase 4 implements a runtime-neutral lifecycle around an already resolved and explicitly authorized plan.

- State transitions are centrally validated: `PENDING`, `RUNNING`, `RETRY_WAIT`, then one terminal state (`SUCCEEDED`, `FAILED`, `CANCELLED`, or `TIMED_OUT`). Terminal states cannot be reopened.
- A single monotonic deadline applies to the entire plan. A thread-safe cancellation token is checked before and after adapter invocations and during retry waits.
- Cancellation and timeout are cooperative. Adapters must poll the supplied execution context. The host does not claim it can safely preempt arbitrary blocking Python code; a non-cooperative adapter may continue after the caller's deadline.
- Retries are opt-in (default one attempt, maximum five). An outcome must explicitly be retryable, the descriptor must declare `idempotent: true`, and the adapter must declare `supports_idempotency = True`.
- Every attempt for the same capability within one execution of one plan receives the same opaque idempotency key; a separate execution receives a distinct key. The adapter must enforce deduplication at its effect boundary. This does not guarantee exactly-once effects and is not authorization.
- Authorization is verified and consumed once before lifecycle execution. Retries remain inside that authorization and do not mint or consume another decision.
- Immutable lifecycle events expose state, step identity, attempt and elapsed offset, but not input values, raw idempotency keys, adapter summaries, credentials, or exception text.

No rollback, hard preemption, durable replay protection, distributed idempotency store, or exactly-once guarantee is implied. Production adapters must declare their actual cancellation and idempotency limitations.

### 5.7 Validate

Execution success is not equivalent to task completion.

ODD determines the required verification strategy. Validation checks the actual result against the requested outcome, capability output contract, repository state, and applicable tests. Failed or missing evidence must remain visible.

### 5.8 Learn

Feedback may improve descriptions, ranking signals, or future capability quality only when its provenance is retained.

Learning must:
- distinguish observed outcomes from user feedback and model inference;
- avoid converting one successful execution into a universal policy;
- never alter authorization rules;
- never silently rewrite canonical descriptors or runtime adapters;
- support inspection, correction, and rollback of derived ranking data.

## 6. Core conceptual interfaces

The first implementation should expose small interfaces with explicit inputs and outputs. Names are illustrative; the implementation language and concrete module layout are intentionally deferred until the contract is accepted.

| Interface | Responsibility | Must not do |
|---|---|---|
| `CapabilitySource` | Read descriptors and source metadata. | Execute descriptors or authorize them. |
| `DiscoveryProvider` | Aggregate and validate source inventories. | Rank or execute candidates. |
| `CapabilitySelector` | Filter and deterministically rank candidates. | Resolve entrypoints or execute. |
| `CapabilityResolver` | Resolve identity, dependencies, inputs, and invocation plan. | Acquire side-effecting dependencies without authorization. |
| `AuthorizationPolicy` | Decide whether this exact invocation is permitted. | Infer approval from selection or prior unrelated operations. |
| `ExecutionAdapter` | Invoke a resolved capability within granted authority. | Change scope or escalate permissions. |
| `ResultValidator` | Evaluate outputs and evidence against expectations. | Mark unverified work complete. |
| `FeedbackStore` | Persist attributable feedback and outcome signals. | Mutate policy or canonical descriptors silently. |

The initial implementation may provide in-process implementations. No network service or persistent database is implied by these interfaces.

## 7. Data and failure contracts

Operations should return typed outcomes rather than ambiguous null values or success-shaped fallbacks.

At minimum, distinguish:
- `SUCCESS`
- `NO_MATCH`
- `UNAVAILABLE`
- `INVALID_REQUEST`
- `INVALID_DESCRIPTOR`
- `IDENTITY_CONFLICT`
- `INCOMPATIBLE_VERSION`
- `MISSING_INPUT`
- `DEPENDENCY_ERROR`
- `AUTHORIZATION_REQUIRED`
- `AUTHORIZATION_DENIED`
- `RESOLUTION_ERROR`
- `EXECUTION_ERROR`
- `TIMED_OUT`
- `CANCELLED`
- `VALIDATION_FAILED`

Each failure should include a stable machine-readable code, a concise human-readable explanation, operation correlation identity, and safe diagnostic context. Never include secrets or sensitive input values in logs.

A partial discovery failure must be distinguishable from a complete inventory. Consumers must not interpret a partial inventory as proof that a capability does not exist.

## 8. Determinism and isolation requirements

For discovery and selection:
- Normalize input data before comparison.
- Use explicit ordering and stable tie-breakers.
- Do not rely on hash-map iteration order, filesystem enumeration order, wall-clock time, or nondeterministic model output.
- Pin the inventory snapshot and selector/policy version for each operation.
- Validate limits as positive integers; reject booleans where integer values are expected.
- Reject malformed types and unsupported parameter combinations at the boundary.
- Keep operation-local state isolated; never reuse mutable candidate or evaluation state across requests.
- Make duplicate identity handling explicit and deterministic; do not silently choose one conflicting source.

These requirements are acceptance criteria for the discovery/selection implementation, not claims about existing code.

## 9. Security and trust boundaries

Capability metadata and source content are untrusted input until validated. A descriptor cannot instruct the host to ignore policy, reveal secrets, or execute a different entrypoint.

The implementation must consider:
- source allowlists and trust levels;
- path traversal and repository-boundary escapes;
- command/argument injection;
- unsafe dependency acquisition;
- secret exposure through inputs, logs, or outputs;
- permission escalation and confused-deputy behavior;
- stale or substituted descriptors between selection and execution;
- integrity verification where source types support it.

The resolved invocation must be bound to the descriptor identity/version and provenance that were reviewed and authorized. Re-check this binding immediately before execution.

## 10. Runtime adapter contract

Runtime adapters map native skills, tools, MCP servers, plugins, commands, or agent facilities to the common descriptor and execution contract.

An adapter must declare:
- supported capability kinds;
- runtime and version constraints;
- input/output translation behavior;
- permission enforcement capabilities;
- cancellation/timeout support;
- known limitations.

A native runtime feature is not automatically a MentorKit capability. It must be explicitly exposed through an adapter and satisfy the same authorization and traceability requirements.

Adapters must not duplicate the ODD workflow or define independent authorization semantics.

## 11. Relationship with the skills catalog

The existing `.mentorkit/skills/REGISTRY.md` remains the canonical index of instruction-oriented skills and their phase-aware activation rules.

A skill is not automatically an executable capability. Initially, skills may be represented as declarative capability descriptors for discovery and recommendation, while execution remains under the native agent's existing skill-loading mechanism.

The capability system must preserve:
- canonical skill definitions in `.mentorkit/skills/<name>/SKILL.md`;
- runtime mirrors and their consistency checks;
- ODD-controlled activation timing;
- the rule that a skill cannot grant authorization or expand scope.

Do not create a second manually maintained skill catalog. Any future bridge must derive metadata from canonical sources or validate generated descriptors against them.

## 12. Incremental implementation roadmap

Implementation proceeds in independently reviewable phases:

| Phase | Scope | Exit criteria |
|---|---|---|
| 0. Contract | This document, invariants, acceptance criteria, documentation links. | Contract reviewed and consistent with ODD. |
| 1. Discovery and deterministic selection | Descriptor schema, source interface, inventory snapshot, filters, stable ranking, validation, isolated operations, unit tests. | Deterministic tests cover malformed inputs, duplicate identities, partial source failure, limits, tie-breaks, and operation isolation. |
| 2. Resolution | Exact snapshot binding, stable-version constraints, dependency graph, typed inputs/defaults, trusted entrypoint references, immutable invocation plan. | Missing, cyclic, incompatible, partial-inventory, untrusted-entrypoint, invalid-input, and substituted descriptors fail closed. |
| 3. Execution interface | Plan digest verification, plan-scoped signed authorization, one-time verifier, adapter protocol, structured outcomes, and recording adapter. | Implemented: all preflight checks fail closed; no adapter invocation without a valid, unexpired, matching, unconsumed authorization. |
| 4. Execution lifecycle | State machine, cooperative timeout/cancellation, bounded retry policy, idempotency boundaries. | Implemented: invalid transitions rejected; one monotonic deadline; retries require explicit idempotency and adapter support. |
| 5. Evidence and feedback | Correlation, provenance, flat output contracts, redacted SQLite evidence, integrity verification, attributable feedback. | Implemented: output contracts are bound to plans; local evidence is transactional and hash-chained; feedback is append-only and cannot mutate policy/capability state. |
| 6. Intelligent ranking | Optional contextual ranking signals and verified capability-targeted feedback. | Implemented: deterministic, bounded, explainable ranking modifies candidate order only; legacy execution-level feedback is excluded. |
| 7. Runtime integration | Incremental adapters for supported agents. | Contract conformance tests pass per runtime; unsupported guarantees are declared. |

Do not implement all phases in one change. Each phase must update its ODD task, tests, relevant documentation, and README when user-facing behavior or architecture changes.

## 13. Acceptance criteria for Phase 0

Phase 0 is complete when:
- this contract exists and is explicitly marked proposed/not implemented;
- ODD, knowledge, planning, and skill-registry responsibilities are not duplicated;
- the lifecycle and trust boundaries are unambiguous;
- selection and authorization are explicitly independent;
- runtime neutrality and incremental adoption are defined;
- the repository README links to the contract and accurately describes its status;
- no executable subsystem is implied to exist.

## 14. Change control

Changes to this contract are architectural changes. They require:
1. evidence from the repository and the relevant implementation phase;
2. an explicit rationale and impact assessment;
3. updated acceptance criteria and tests where applicable;
4. review against ODD and runtime-adapter compatibility.

A proposed capability must never redefine this contract through its own metadata or output.


## 15. Intelligent ranking (Phase 6)

Ranking is an optional, deterministic ordering layer applied only after the existing hard eligibility filters and lexical query-match requirement. It cannot add candidates, restore excluded candidates, change descriptors, grant trust, authorize, or execute.

The selector accepts two optional inputs:

- `SelectionRequest.preferred_tags`: explicit caller context. Each matching preferred tag contributes 10 integer points, capped at +30.
- `RankingProfile`: immutable versioned aggregate counts. The supported profile is derived by `SQLiteEvidenceStore.ranking_profile()` after verifying the feedback hash chain and the referenced execution evidence.

Only feedback that explicitly targets a capability contributes to its profile. Execution-level feedback without a capability target remains auditable but is not attributed to every capability in the execution. The target must appear in the terminal evidence for that execution and is included in the feedback hash-chain payload. Existing version-1 feedback records remain verifiable after the additive SQLite migration; new records use schema version 2.

The scoring formula uses integer arithmetic:

- Lexical relevance: 100 points per distinct matched query token.
- Context: +10 per matching preferred tag, capped at +30.
- Feedback: `numerator = useful - incorrect - incomplete - 2 × unsafe`; `adjustment = sign(numerator) × min(20, floor(20 × abs(numerator) / (4 + useful + incorrect + incomplete + unsafe)))`.
- `other` feedback is retained for audit but does not affect ranking.

The smoothing prior (4) and ±20 cap limit small-sample influence. Feedback never acts as a hard exclusion, including `unsafe`; it is only a bounded negative ranking signal. Explanations report matched terms, contextual tag matches, and aggregate feedback counts/adjustment. Actor identities and rationale text are not exposed to the ranking layer.

Stable tie-breaking remains capability ID, version, then source. With no contextual tags and no ranking profile, the relative order remains the same as lexical-only selection. Ranking profile values are signals, not trusted policy; callers must obtain them from verified evidence where provenance matters.


## 12. Runtime integration — Phase 7

### 12.1 Reference runtime

OpenCode is the first reference runtime. The adapter is exposed through OpenCode's local MCP stdio transport. The runtime-neutral package does not import OpenCode libraries or depend on its configuration format.

The bridge consists of:
- an explicitly configured JSON descriptor source (`.mentorkit/catalog/.mentorkit/capabilities/*.json` by default);
- a runtime-neutral read-only facade for discovery, selection, and resolution;
- a minimal MCP JSON-RPC transport that advertises those operations as tools;
- a small OpenCode entrypoint and non-destructive installer configuration.

The descriptor source is opt-in. It does not scan `.mentorkit/skills/`, agent-specific skill folders, MCP servers, plugins, shell history, or arbitrary repository files. Each catalog file contains exactly one descriptor object. The source enforces file-count and file-size limits and rejects symlinks.

### 12.2 Exposed operations

The OpenCode bridge advertises exactly:
- `capabilities_discover`: returns a bounded inventory view and diagnostics;
- `capabilities_select`: selects candidates from a previously discovered snapshot using the existing deterministic selector;
- `capabilities_resolve`: resolves one exact descriptor against that snapshot and explicit inputs, including dependency-scoped inputs.

The bridge pins snapshots in process memory with a bounded cache. Unknown or evicted snapshot IDs fail closed. Selection and resolution use the existing domain services; they do not implement alternate ranking or dependency semantics.

The runtime view omits arbitrary descriptor metadata, input defaults, raw input values, evidence payloads, and feedback rationale. Requests and responses have explicit size/count limits. Internal exceptions are suppressed at the MCP boundary.

### 12.3 No runtime execution or authorization

The Phase 7 OpenCode bridge is deliberately read-only:
- it does not advertise `execute` or `authorize` tools;
- it does not instantiate or expose `HMACAuthorizationAuthority`;
- MCP tool invocation, skill activation, model intent, or a runtime confirmation prompt is not an authorization decision;
- resolution returns `authorized: false` and `executable: false`;
- the existing `CapabilityExecutor` and lifecycle executor remain available only to trusted host-side callers that already hold a valid plan-scoped authorization.

This boundary must not be relaxed by adding an agent-callable wrapper around the signing authority. A later execution integration requires a separately reviewed design for trusted ODD user approval, signing-key custody, durable cross-process replay protection, adapter permissions, and end-to-end verification. If the runtime cannot enforce the required permission/effect boundary, execution remains unavailable.

### 12.4 Installation

The installer adds a `mentorkit-capabilities` local MCP entry to OpenCode's existing `mcp` configuration while preserving unrelated entries. It uses the project's Python interpreter and the bundled `.opencode/capabilities_mcp.py` entrypoint. The default catalog path is `.mentorkit/catalog/.mentorkit/capabilities/`; the default trusted entrypoint allowlist is empty. Configuration can be overridden through `MENTORKIT_CAPABILITY_CATALOG` and `MENTORKIT_CAPABILITY_ENTRYPOINTS`.

An allowlisted adapter/key pair is only a resolution reference. It does not register executable code or grant permissions. Empty or mismatched allowlists fail closed.

### 12.5 Portability

The facade and transport use the Python standard library and are tested independently of OpenCode. OpenCode is the first runtime-specific configuration adapter. Other runtimes may implement the same read-only operations using their native MCP client configuration, but must preserve the exact snapshot, selection, resolution, redaction, and authorization semantics.


## 13. Broker-to-executor integration — Phase 9 (recording only)

The foreground broker can now call `approve_and_record()` while its ephemeral signing key and durable verifier are still alive. This method:

1. Re-discovers a complete catalog and resolves the request against the current host-owned entrypoint allowlist.
2. Rejects any resolved step whose adapter namespace is not exactly `recording`, before presenting an approval prompt.
3. Obtains the explicit interactive approval and persists the ODD approval event.
4. Calls `CapabilityExecutor` with the exact approved plan, the returned authorization, the broker's `DurableHMACAuthorizationVerifier`, and the broker-owned `RecordingExecutionAdapter`.
5. Commits the single-use SQLite authorization claim before the adapter invocation.

The method accepts no adapter mapping, callable, factory, module path, or command from its caller. A denial returns no execution result and invokes no adapter. The recording adapter retains only entrypoint keys and input field names; raw input values are not included in its invocation record or result.

This is a host-side integration seam and a verification instrument, not production execution. The default `python -m capabilities.approve` CLI remains approval-only and prints `Execution: DISABLED`; it does not call `approve_and_record()`. The OpenCode MCP bridge remains read-only and must not import broker, executor, signing, verifier, or replay modules. No real adapter, external effect, lifecycle retry, background service, IPC, or agent-facing execution path is enabled.
