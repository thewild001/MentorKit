# capability-discovery-selection

## Objective

Implement the Phase 1 discovery and deterministic selection foundation described by ` .mentorkit/capabilities/runtime/CONTRACT.md`. Keep the subsystem runtime-neutral, read-only, deterministic, isolated per operation, and independent of resolution, authorization, and execution.

## Specs

S1. Capability descriptors are validated at the boundary and represented as immutable values.
- Acceptance: missing/invalid required fields and malformed constraints are rejected with stable diagnostics.
- Checks: unit tests for valid descriptors, malformed data, and immutable nested values.

S2. Discovery aggregates explicitly configured sources into an immutable, provenance-aware inventory snapshot.
- Acceptance: source failures are visible; partial inventories are distinguishable from complete inventories; invalid descriptors are reported; conflicting identities are excluded rather than silently selected.
- Checks: tests for empty sources, invalid descriptors, source exceptions, exact duplicates, and conflicting duplicates.

S3. Selection applies deterministic hard filters before relevance ranking.
- Acceptance: kind/runtime/platform/repository constraints cannot be overridden by relevance; tie-breaks are stable; exclusions carry reasons.
- Checks: repeated-run, filter precedence, and tie-break tests.

S4. Requests are strictly validated and each operation is isolated.
- Acceptance: non-empty query, supported filter types, and positive bounded result limits; booleans are not accepted as integers; no mutable state leaks between operations.
- Checks: invalid-input, result-limit, and cross-operation isolation tests.

S5. Phase 1 has no resolution, authorization, or execution behavior.
- Acceptance: public API exposes discovery and selection only; no entrypoint is invoked and no side effects occur.
- Checks: API and regression tests.

## Tasks

- [x] T1 — Inspect capability contract, repository Python conventions, tests, and ODD task template
  - Spec: S1-S5
  - Route: ` .mentorkit/capabilities/runtime/CONTRACT.md`, `tests/`, `.opencode/mentorkit.py`
  - Commit: 2a4ac35848d7ff50490567e01cd9920fe97adeba
- [x] T2 — Implement immutable descriptor, source, inventory, and diagnostic models
  - Spec: S1-S2
  - Route: ` .mentorkit/capabilities/runtime/`
  - Commit: 8f32606ada46e65fb47be149ed1fd22d1a023b35
- [x] T3 — Implement discovery aggregation, provenance, partial failures, and identity-conflict handling
  - Spec: S2
  - Route: ` .mentorkit/capabilities/runtime/discovery.py`
  - Commit: 8a54e9cc6322c672964be6b28ea2dac0a5a51326
- [x] T4 — Implement deterministic selector, hard filters, explanations, and bounded request validation
  - Spec: S3-S4
  - Route: ` .mentorkit/capabilities/runtime/selection.py`
  - Commit: e5cbb898c8bfec017c9e5412fee9080dcfec5cba
- [x] T5 — Add comprehensive unit and regression tests
  - Spec: S1-S5
  - Route: `tests/test_capabilities.py`
  - Commit: 8fdef45d470683a4e83cdfc88947f067efa0a45b
- [x] T6 — Update README and capability documentation to reflect the implemented Phase 1 boundary
  - Spec: S1-S5
  - Route: `README.md`, ` .mentorkit/capabilities/runtime/README.md`
  - Commit: ad30769384ddb5d54a5e0b419d5975abce703836; e2f68a3f34a5db438a7a55bcc979a61d48790852
- [x] T7 — Run tests, record evidence, and close this phase
  - Spec: S1-S5
  - Route: verification and this task
  - Commit: 7e3e72a84bc3fddd46de8078d3519caa71575451

## Verification

- [x] S1 — immutable descriptor/request models and strict validation verified
- [x] S2 — source provenance, invalid descriptors, conflicts, partial and unavailable inventories verified
- [x] S3 — hard-filter precedence, relevance ranking, Unicode matching and stable tie-breaks verified
- [x] S4 — malformed requests, boolean/range limits and operation isolation verified
- [x] S5 — public API remains discovery/selection only; no resolution, authorization or execution implemented
- [x] Tests/checks: GitHub Actions Platform Smoke Test run [46780769380](https://github.com/thewild001/MentorKit/actions/runs/46780769380) — 38 tests passed, 1 intentionally skipped; Ubuntu, macOS and Windows jobs passed
- [x] Regressions: existing PRD extractor and skill-registry suites passed in the same run; all six agent context-selection jobs passed

## Log

L1. User authorized continuation with Phase 1 on the existing isolated branch.
L2. Repository inspection confirmed the project uses Python 3.12 in a shared runtime script, has standard-library unittest tests, and has no root pyproject.toml. The capability package remains dependency-free and is not wired into the bootstrap or agent runtimes.
L3. CI run 46780769380 completed successfully on 2026-12-02: Ubuntu, macOS and Windows smoke jobs passed; the test step ran 38 tests with 1 intentional skip. Six runtime context-selection jobs and existing regression suites passed.

## Delivery

- Status: complete
- Branch: feat/capability-system-contract
- Review candidate: ready; PR not created
- Next step: Phase 2 — capability resolution, in a separately authorized work unit
