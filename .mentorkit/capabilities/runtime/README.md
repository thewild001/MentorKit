# Capability discovery, selection, resolution, authorized execution, and lifecycle

This package implements Phases 1–7 of [the capability-system contract](CONTRACT.md), Phase 8's foreground ODD approval broker and durable replay ledger, and Phase 9's broker-to-executor integration restricted to the side-effect-free recording adapter. The core remains runtime-neutral and uses only the Python standard library. The premium terminal approval renderer uses optional Rich; a plain standard-library fallback remains available. Phase 7 adds an OpenCode MCP bridge for read-only discovery, selection, and resolution; execution remains unavailable through the runtime.

## Current boundary

Implemented:
- immutable descriptor, request, result, and resolution-plan models, including an explicit `idempotent` declaration (false by default);
- a transport-independent `CapabilityRuntimeAdapter` protocol for read-only discovery, selection, and resolution;
- explicit capability sources, provenance, and immutable inventory snapshots;
- visible invalid-descriptor and source-failure diagnostics;
- partial/unavailable inventory states and duplicate-identity conflict handling;
- deterministic hard eligibility filters and explainable lexical/contextual ranking;
- optional preferred-tag context with a bounded additive score;
- verified, capability-targeted feedback aggregates with a bounded, smoothed ranking adjustment;
- backward-compatible SQLite feedback migration with legacy hash-chain verification;
- strict dependency declarations and stable version-constraint evaluation;
- dependency-graph resolution with cycle detection and stable topological ordering;
- typed scalar input validation, defaults, enumerations, and bounds;
- trusted adapter/key entrypoint allowlisting;
- immutable, traceable invocation plans with permissions, effects, and idempotency semantics preserved;
- canonical plan integrity digests;
- HMAC-authenticated, plan-scoped authorization decisions issued only after an explicit host-side approval event;
- a foreground approval broker that rebuilds the inventory, re-resolves requests, derives the OS principal, and owns an ephemeral signing key;
- a SQLite ODD approval-event ledger with schema versioning, append-only rows, and a tamper-evident hash chain;
- broker-owned DurableHMACAuthorizationVerifier integration with atomic SQLite single-use claims;
- broker-to-executor handoff through `CapabilityExecutor`, restricted to the broker-owned `RecordingExecutionAdapter` and the exact `recording` adapter namespace;
- one-time in-process authorization consumption and replay rejection;
- a narrow execution adapter protocol, structured outcomes, and a side-effect-free recording adapter;
- an explicit lifecycle state machine with cooperative cancellation and monotonic deadlines;
- bounded retries gated by retryable outcomes, descriptor idempotency, and adapter idempotency support;
- immutable lifecycle events with sensitive values and adapter-provided summaries excluded.

Not implemented:
- cryptographic protection of the local approval ledger against a compromised same-user account (explicitly out of scope);
- a persistent or cross-process authorization grant (broker grants are ephemeral and die with the process);
- real runtime execution adapters or external invocation (the only broker integration is recording-only and has no external effects);
- dependency installation or network resolution;
- hard preemption of non-cooperative adapters;
- rollback or exactly-once effect guarantees;
- remote/distributed evidence storage or automatic feedback-driven policy updates;
- automatic scanning of the skills registry or agent runtime directories.

The low-level HMAC authority is now held by CapabilityApprovalBroker, never by the agent-facing MCP process. The broker accepts a bounded request envelope, validates an ODD task reference, re-discovers a complete catalog, resolves the selected capability and dependencies against a host-owned entrypoint registry, and constructs the approval display itself. The OS principal and policy version are broker-derived. A confirmed decision is persisted as an ODD approval event and bound to a short-lived HMAC decision; the broker's DurableHMACAuthorizationVerifier claims each decision/nonce atomically in SQLite before any future effect. The default CLI remains approval-only: it does not execute capabilities, and its in-memory grant is invalidated when the process exits. The separate trusted-host API method `CapabilityApprovalBroker.approve_and_record()` proves the in-process handoff to `CapabilityExecutor`, but accepts no caller-supplied adapter and rejects all adapter namespaces except `recording` before prompting. It uses the broker-owned `RecordingExecutionAdapter` and durable verifier; the SQLite claim is committed before invocation. This adapter records entrypoint keys and input field names only, performs no external effects, and is not a production execution adapter. The event ledger's hash chain detects corruption/partial edits but is not a trust anchor against a same-user attacker. Discovery, selection, and resolution remain read-only; a resolved plan is not permission to execute. See the [authorization threat model](AUTHORIZATION-THREAT-MODEL.md) and [ODD implementation task](../../odd/tasks/capability-trusted-authorization.md).

## Premium terminal approval interface

The foreground broker presents approval through `MENTORKIT · SECURITY GATE`. When the optional Rich dependency is installed and the output is an interactive terminal, the CLI renders a branded review panel with clear hierarchy, capability scope, ODD context, permissions, declared effects, redacted input metadata, plan digest, and the exact approval challenge. Descriptor-authored values are rendered as plain text rather than Rich markup, and terminal control characters are removed before display.

Install the optional presentation dependency in an isolated virtual environment (recommended, including on Homebrew-managed Python):

**Linux / macOS**

```bash
python3 -m venv .venv-security-gate
source .venv-security-gate/bin/activate
python -m pip install -r .mentorkit/capabilities/runtime/requirements-ui.txt
PYTHONPATH=.mentorkit/capabilities/runtime python -m capabilities.approve --help
```

**Windows (PowerShell)**

```powershell
py -3 -m venv .venv-security-gate
.\.venv-security-gate\Scripts\Activate.ps1
python -m pip install -r .mentorkit/capabilities/runtime/requirements-ui.txt
$env:PYTHONPATH = ".mentorkit\capabilities\runtime"
PYTHONPATH=.mentorkit/capabilities/runtime python -m capabilities.approve --help
```

The dependency is optional; omit this installation to use the standard-library renderer.

Without Rich, the same approval data and confirmation protocol are rendered using the standard library. Redirected stdin/stdout are still rejected; the exact challenge, expiry checks, broker validation, HMAC signing, SQLite event ledger, and single-use claims are unchanged. The UI is a presentation adapter only: it cannot issue grants or execute capabilities. It does not classify risk from capability names or infer effects that the descriptor has not declared.

## OpenCode MCP bridge (Phase 7)

The installer configures the local `mentorkit-capabilities` MCP server for OpenCode without replacing other MCP entries. The server is started with the project Python interpreter and `.opencode/capabilities_mcp.py`. It advertises exactly three read-only tools:

- `capabilities_discover`: reads explicitly configured JSON descriptors.
- `capabilities_select`: applies deterministic eligibility and ranking to a pinned inventory snapshot.
- `capabilities_resolve`: validates inputs, dependencies, and adapter/key references and returns a non-executable plan.

By default, descriptors are read from `.mentorkit/capabilities/catalog/*.json`; each file contains one descriptor object. The installer creates the directory but does not invent or register capabilities. The source is opt-in and does not scan `.mentorkit/skills`, runtime skill folders, or arbitrary repository files. Set `MENTORKIT_CAPABILITY_CATALOG` to use another explicit directory.

The server also receives `MENTORKIT_CAPABILITY_ENTRYPOINTS`, a JSON object mapping trusted adapter IDs to allowed entrypoint keys. The installer initializes it as `{}`; populate it only with reviewed identifiers that exist in a trusted host integration. This allowlist is not an execution permission. With an empty or mismatched allowlist, resolution fails closed.

Example OpenCode configuration (the installer writes the equivalent entry):

```json
{
  "mcp": {
    "mentorkit-capabilities": {
      "type": "local",
      "command": ["/path/to/python", "/path/to/project/.opencode/capabilities_mcp.py"],
      "environment": {
        "MENTORKIT_CAPABILITY_CATALOG": "/path/to/project/.mentorkit/capabilities/catalog",
        "MENTORKIT_CAPABILITY_ENTRYPOINTS": "{}"
      },
      "enabled": true
    }
  }
}
```

The CI smoke test starts the installed server as a subprocess and verifies MCP initialization, tool discovery, and a discovery call. This verifies the transport and bridge contract, not a full interactive OpenCode session; end-to-end validation inside the OpenCode application remains a manual follow-up.

The MCP bridge deliberately has no `execute` or `authorize` tool and does not load `HMACAuthorizationAuthority`. OpenCode approval prompts, skill activation, and model intent are not authorization decisions. The trusted approval flow is a manually launched host CLI, not an MCP tool. Runtime execution still requires a separate reviewed design for real host adapters, permission enforcement, and end-to-end effect verification.


## Trusted foreground approval broker (Phase 8)

The broker is deliberately separate from the OpenCode MCP process. Run it yourself from a terminal you opened independently of the agent. The agent may prepare the request JSON, but it must not launch the broker in your place or type the confirmation challenge.

A request file contains only the capability identity, an ODD task reference, and explicit input values:

```json
{
  "capability_id": "project:review",
  "odd_reference": ".mentorkit/odd/tasks/code-review.md",
  "inputs_by_capability": {
    "project:review": {
      "diff": "..."
    }
  }
}
```

Create a host-owned entrypoint allowlist outside the workspace. On POSIX systems it must be owned by the current user and have mode `0600` or stricter. Store the request file outside the workspace too (it may contain raw input values) and protect it with mode `0600`:

```json
{
  "review-adapter": ["review"]
}
```

Example setup and invocation (from the project root):

```bash
mkdir -p ~/.config/mentorkit
chmod 700 ~/.config/mentorkit
cat > ~/.config/mentorkit/entrypoints.json <<'JSON'
{"review-adapter":["review"]}
JSON
chmod 600 ~/.config/mentorkit/entrypoints.json
chmod 600 /path/to/approval-request.json

PYTHONPATH=.mentorkit/capabilities/runtime python -m capabilities.approve \
  --project-root "$PWD" \
  --request /path/to/approval-request.json \
  --entrypoints ~/.config/mentorkit/entrypoints.json
```

The command has no `--yes`, confirmation flag, or environment-based approval path. It rejects redirected stdin/stdout. The broker then validates that the ODD task exists, is still active, and has a non-empty Objective section (shown to the operator), discovers a fresh complete catalog, resolves the requested capability and dependency graph against the host entrypoint allowlist, rejects any step without explicit permissions and effects, and derives the OS principal and policy version internally, displays the ordered scope and exact plan digest, records approved or denied decisions in a local SQLite ODD event ledger, and issues a short-lived HMAC authorization decision in memory.

The default state database is stored outside the project workspace under the user's OS-specific state directory. `--state-dir` can override it, but it must remain outside the workspace. The entrypoint registry must also be outside the workspace. Windows relies on the user's OS-protected local profile/ACLs; the CLI does not claim to audit NTFS ACL correctness.

**Sensitive input warning:** the request file contains raw input values. Keep it outside the workspace with restrictive permissions and remove it when no longer needed. Never put passwords, API tokens, credentials, or low-entropy secrets in capability inputs: the plan digest and field fingerprints are integrity identifiers, not encryption, and can permit offline guessing. If the human cannot understand the relevant input values from the declared purpose and metadata, deny approval.

**Operational security boundary:** this CLI is a manual approval surface, not a hard security boundary against an agent that has unrestricted shell execution under the same OS account. Such a process may launch its own pseudo-terminal or otherwise control same-user processes; TTY checks cannot prove a human is present. The broker removes the easy programmatic approval-surface injection path, but same-user code execution remains outside the guarantee. If that threat is in scope, add OS-native step-up authentication (for example, platform authentication) or run the broker under a separate OS identity before treating it as a strong authorization boundary.

**Important limitations:** this is an approval broker, not an execution command. The CLI prints the event receipt and discards its in-memory grant when it exits; a broker restart rotates the signing key and invalidates outstanding grants. The event hash chain detects accidental corruption and partial modification, not a malicious same-user attacker able to rewrite the entire database. No capability is executed and the MCP bridge remains read-only.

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

`CapabilityExecutor` preflights every adapter before consuming authorization, then invokes plan steps in their resolved dependency order. If a step fails, later steps are not invoked; earlier successful steps are retained in the structured result. There is no automatic rollback or retry. Adapter exceptions are suppressed from result diagnostics to avoid leaking secrets. Adapters are trusted code and must not return sensitive values in `AdapterOutcome.summary`.

`RecordingExecutionAdapter` records only entrypoint keys and input names. It performs no external effects and is intended for tests, not production execution.

## Execution lifecycle (Phase 4)

Use `CapabilityLifecycleExecutor` with adapters implementing `invoke(entrypoint_key, inputs, context)`. The context provides a monotonic deadline, a thread-safe cancellation token, the current attempt number, and a stable idempotency key. Long-running adapters must call `context.check()` regularly and honor cancellation.

```python
from capabilities import (
    CapabilityLifecycleExecutor, LifecycleAdapterOutcome,
    RetryPolicy, CancellationToken,
)

class MyAdapter:
    supports_idempotency = True

    def invoke(self, entrypoint_key, inputs, context):
        context.check()  # repeat during long-running work
        return LifecycleAdapterOutcome(True, "completed")

result = CapabilityLifecycleExecutor().execute(
    resolution.plan,
    decision,  # explicit Phase 3 decision, scoped to this exact plan
    adapters={"review-adapter": MyAdapter()},
    verifier=verifier,
    timeout_seconds=120,
    cancellation=CancellationToken(),
    retry_policy=RetryPolicy(max_attempts=2),
)
```

Retries are disabled by default (`max_attempts=1`) and capped at five attempts. A retry occurs only when the adapter reports a retryable failure, the resolved descriptor declares `idempotent: true`, and the adapter declares `supports_idempotency = True`. Every attempt for one capability within a single execution of a plan receives the same key; a separate execution receives a distinct key. The adapter must enforce deduplication at the external effect boundary.

Timeouts and cancellation are cooperative, not forced preemption. A non-cooperative blocking adapter may continue running after the deadline; a timeout does not imply rollback. The lifecycle returns immutable state-transition events and does not copy adapter summaries, raw idempotency keys, inputs, or exception text into its result. Authorization is still consumed once before execution; retries do not bypass or renew it.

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

## Evidence and feedback (Phase 5)

Capability descriptors may declare a flat scalar output contract:

```python
"outputs": {"summary": "string", "findings": "integer", "passed": "boolean"}
```

Only string, integer, number, and boolean are supported. Every declared field is required; undeclared fields are rejected. Boolean values are not accepted as integers/numbers. Output validation occurs before the lifecycle reports a successful step. Output payloads are not persisted; only a SHA-256 digest is attached to the step result.

Evidence is opt-in. The caller supplies an explicit SQLite path and persists a lifecycle result against its exact resolved plan:

```python
from capabilities import SQLiteEvidenceStore

with SQLiteEvidenceStore(".mentorkit/evidence.sqlite3") as store:
    receipt = store.append_execution(result, resolution.plan, correlation_id="trace-123")
    verified = store.verify_execution(result.execution_id)
```

The store commits an execution and its ordered lifecycle events in one transaction. It rejects duplicate execution IDs and exposes no update/delete API; SQLite triggers also reject updates and deletes. The per-execution hash chain detects sequence gaps and record modification. It is not a digital signature or external trust anchor and cannot prevent an attacker with full file access from rewriting the complete database.

Feedback is explicit and attributed:

```python
store.append_feedback(
    result.execution_id, actor="reviewer-1", category="incomplete",
    rationale="The result omitted one required check.",
)
store.verify_feedback_chain()
```

Allowed categories: useful, incorrect, incomplete, unsafe, other. Feedback requires an existing execution and is append-only. The rationale is caller-authored; do not include credentials, secrets, or sensitive payloads (the library bounds length but does not perform semantic secret detection). It is stored as an observation only: it cannot change descriptors, trust, policy, ranking, permissions, or authorization. No raw inputs, credentials, adapter summaries, exceptions, idempotency keys, or output payloads are written to evidence.

## Intelligent ranking (Phase 6)

Ranking is optional and only changes the order of candidates that already pass hard filters and lexical query matching. It cannot add candidates, bypass eligibility, authorize, or execute.

Use caller-provided context and, where available, a verified profile from the evidence store:

```python
from capabilities import CapabilitySelector, SelectionRequest, SQLiteEvidenceStore

with SQLiteEvidenceStore(".mentorkit/evidence.sqlite3") as store:
    profile = store.ranking_profile()

selection = CapabilitySelector().select(
    inventory,
    SelectionRequest(query="review", available_inputs=("diff",), preferred_tags=("quality",)),
    ranking_profile=profile,
)
```

Only feedback explicitly targeted to a capability contributes. Feedback about an entire execution without a target remains auditable but is excluded from ranking. The store verifies the feedback chain and each referenced execution before producing aggregate counts; actor identities and rationale text are not passed to the selector.

Scoring is deterministic integer arithmetic: 100 points per matched query token; +10 per preferred-tag match (maximum +30); feedback adjustment bounded to ±20 and smoothed by a prior of 4. The numerator is useful − incorrect − incomplete − 2×unsafe. The other category is audit-only. Every applied signal appears in candidate reasons. Even unsafe feedback is only a ranking signal, never an eligibility exclusion.

Legacy version-1 feedback rows remain verifiable after schema migration. New feedback rows use schema version 2 and bind the optional capability target into the hash chain.

## Selection semantics

Hard filters run before ranking: kind, runtime, platform, repository, and required-input availability. Relevance counts normalized Unicode query tokens shared with the descriptor identity, name, description, and tags. Ordering is deterministic: descending score, then identity, version, and source. This is a lexical baseline, not semantic/LLM ranking.

`max_results` must be an integer from 1 through 100; booleans and numeric strings are rejected.

## API

- Discovery: `CapabilitySource`, `StaticCapabilitySource`, `DiscoveryProvider`.
- Selection: `CapabilitySelector`, `SelectionRequest`, `SelectionResult`.
- Resolution: `CapabilityResolver`, `ResolutionResult`, `ResolutionPlan`, `compute_plan_digest`.
- Execution: `CapabilityExecutor`, `ExecutionAdapter`, `ExecutionResult`, `ExecutionFailure`, `RecordingExecutionAdapter`.
- Evidence: `SQLiteEvidenceStore`, `EvidenceReceipt`, `FeedbackReceipt`, `EvidenceIntegrityError`.
- Output validation: `validate_capability_output`.
- Lifecycle: `CapabilityLifecycleExecutor`, `LifecycleAdapter`, `LifecycleAdapterOutcome`, `LifecycleExecutionResult`, `LifecycleState`, `LifecycleEvent`, `ExecutionContext`, `CancellationToken`, `RetryPolicy`.
- Authorization: `AuthorizationDecision`, `ExecutionScope`, `HMACAuthorizationAuthority`, `HMACAuthorizationVerifier`, `SQLiteAuthorizationClaimStore`, `DurableHMACAuthorizationVerifier` (Phase 8 host-side primitive).
- Approval presentation: `ApprovalRequest`, `ApprovalScopeItem`, `InputDisclosure`, `ApprovalOutcome`, `ApprovalSurface`, `CLIApprovalSurface` (Phase 8 UI-only adapter; not an authorization source).
- Entrypoints: `EntrypointRef`, `TrustedEntrypointRegistry`, `ResolvedEntrypoint`.
- Declarations: `CapabilityDescriptor`, `DependencySpec`, `InputSpec`.

Use the canonical skill registry for skills. This package does not create or maintain a second skills catalog.


### Phase 8 durable replay primitive

`SQLiteAuthorizationClaimStore` requires an explicit on-disk SQLite path (not `:memory:`), checks the schema version, and atomically claims both decision ID and nonce under `BEGIN IMMEDIATE`. `DurableHMACAuthorizationVerifier` performs the existing signature/plan/expiry checks and then commits the durable claim before returning authorization success. A storage error fails closed. Symlink database paths are rejected; POSIX database files are restricted to mode `0600`. On Windows, use a directory protected by the current user's ACL. Recreating a verifier against the same database rejects a previously consumed decision; a broker restart must also rotate its ephemeral HMAC key, invalidating outstanding decisions. This is at-most-once authorization consumption, not exactly-once effects. The primitive is host-side only and is not imported by the OpenCode MCP bridge. The interactive broker, ODD approval-event integration, and executor wiring remain pending.


The package root lazily exposes host execution, lifecycle, and evidence APIs. Importing `capabilities.runtime` for the OpenCode bridge does not import `capabilities.execution`, `capabilities.lifecycle`, or `capabilities.evidence`; a subprocess regression test guards this boundary. Host applications that explicitly request execution exports load those modules on demand.


### Phase 8 CLI approval surface (initial increment)

The runtime-neutral approval UI contracts are defined in `capabilities.approval`:
`ApprovalRequest`, `ApprovalScopeItem`, `InputDisclosure`, `ApprovalOutcome`, and
the `ApprovalSurface` port. The first adapter is `CLIApprovalSurface` in
`capabilities.approval_cli`.

The CLI requires interactive stdin and stdout, displays the ordered scope,
entrypoints, declared permissions/effects, and input metadata, and asks the
operator to type `APPROVE <first-12-hex-plan-digest>`. All other responses,
including EOF/incomplete input, deny. Terminal control/format characters in
descriptor-authored display strings are removed. Raw input values are not part
of the display contract; only field name, declared type, length, and a
SHA-256 fingerprint prefix are shown.

**Security boundary:** the surface returns only an `ApprovalOutcome`. This is
an untrusted presentation result, not an ODD approval event, signed
authorization, or receipt. `isatty()` rejects redirected streams but cannot
prove terminal independence or human presence. The trusted foreground broker
rebuilds and validates the request, derives the principal independently, and
persists the ODD approval event before issuing authorization. See the Phase 8
and Phase 9 sections below for the broker and recording-only host integration.


## Recording-only broker/executor integration (Phase 9)

The integration is intentionally a narrow host-side API, not a new CLI or MCP operation. A trusted host test or integration can construct `CapabilityApprovalBroker` and call:

```python
result = broker.approve_and_record(command)

if result.approval.approved and result.execution is not None:
    print(result.execution.status)
```

The broker itself creates and owns the only permitted adapter. The resolved plan must use the literal adapter namespace `recording`; otherwise the operation fails before requesting approval. After approval, `CapabilityExecutor` verifies the exact plan and consumes the grant through `DurableHMACAuthorizationVerifier`, which commits the decision/nonce claim in SQLite before the recording adapter is invoked.

The method returns the approval receipt and, only for an approved request, a structured execution result. A denial returns `execution=None`. The recording adapter stores only the entrypoint key and sorted input field names. It does not store input values or perform the declared external effect.

**The normal `python -m capabilities.approve` command remains approval-only.** It does not call this method, does not expose an execution flag, and continues to print `Execution: DISABLED`. The OpenCode MCP bridge remains read-only. This phase does not ship real adapters, permission enforcement for external effects, retries, rollback, exactly-once guarantees, or agent-callable execution.


## Manual end-to-end validation

The automated suite validates the real approval renderer through TTY-like
test streams: exact-challenge approval and explicit denial both traverse the
interactive prompt; expiry is rejected by the same CLI surface before rendering
a prompt. The broker tests assert that denial and expiry produce no recording
invocation, while retaining the ODD event-chain checks. Broker-to-executor
integration, replay protection, redaction, and cross-platform behavior are also
covered. A human-operated terminal run remains necessary to validate the
experience in an actual terminal session. Follow
[`SECURITY_GATE_MANUAL_TEST.md`](SECURITY_GATE_MANUAL_TEST.md).

The procedure is recording-only and does not enable real adapters or external
effects. It must be launched by the operator from an independently opened
terminal; do not delegate the challenge entry to an agent.
