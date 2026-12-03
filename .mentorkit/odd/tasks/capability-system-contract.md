# Capability System Contract

## Objective
Define the runtime-neutral contract for reusable engineering capabilities before implementing discovery, selection, resolution, authorization, or execution.

## Specs
- S1: The capability system is subordinate to ODD and does not introduce a competing workflow.
- S2: Discovery, selection, authorization, resolution, and execution are separate operations with explicit boundaries.
- S3: Discovery and selection are deterministic and side-effect free; neither executes a capability nor grants permission.
- S4: Authorization is explicit, scoped, and evaluated immediately before any execution with side effects.
- S5: Capability identity, version, inputs, dependencies, provenance, and declared effects are represented in a runtime-neutral contract.
- S6: Runtime adapters translate native mechanisms to the common contract without changing its semantics.
- S7: Missing, ambiguous, invalid, or unavailable capabilities fail closed and produce explainable outcomes.
- S8: Documentation defines acceptance criteria for subsequent implementation phases without claiming those phases already exist.

## Tasks
- [x] T1: Inspect the current main branch and existing ODD, codebase-knowledge, planning, and skill-registry contracts.
- [x] T2: Create an isolated implementation branch.
- [x] T3: Define the capability-system contract and architectural invariants.
- [x] T4: Link the contract from the repository README and clarify implementation status.
- [x] T5: Review consistency, links, and acceptance criteria; record verification evidence.

## Verification
- Confirm the new contract does not contradict ODD authorization, scope, persistence, or runtime-adapter rules.
- Confirm every lifecycle stage has a defined responsibility and explicit non-responsibilities.
- Confirm the README distinguishes the existing skill catalog from the proposed capability-system core.
- Check internal Markdown links and inspect the final branch diff.

## Log
- 2026-12-01: Inspected main at `4d26cb712a50c6f11e33db01b9bb94e001e63142`. No executable capability-discovery/selection subsystem matching the earlier proposed interfaces exists in the current tree. Existing skills are file-based instructions indexed by ` .mentorkit/skills/REGISTRY.md`.
- 2026-12-01: Created isolated branch `feat/capability-system-contract` from main.
- 2026-12-01: Added ` .mentorkit/capabilities/runtime/CONTRACT.md` and linked it from the root README; documented that the executable engine is not yet implemented.
- 2026-12-01: Static verification confirmed all referenced contract paths exist, README navigation/status links are present, and the contract covers separation of discovery/selection/authorization/execution, fail-closed behavior, runtime neutrality, and incremental phases. No runtime tests were applicable because this phase adds documentation only.

## Delivery
- Branch: `feat/capability-system-contract`
- PR: pending
- Merge: not authorized
