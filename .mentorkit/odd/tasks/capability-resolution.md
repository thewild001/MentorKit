# capability-resolution

## Objective

Implement Phase 2 of ` .mentorkit/capabilities/runtime/CONTRACT.md`: resolve an exact selected descriptor from a pinned inventory into an immutable, deterministic invocation plan. Validate dependency identities and version constraints, dependency graph integrity, declared inputs/defaults, and trusted entrypoint references.

Resolution remains read-only. It must not authorize, install, execute, invoke adapters, access credentials, or mutate repository/runtime state. ODD remains the sole workflow and authorization authority.

## Specs

S1. A selected capability is bound to the exact descriptor in the supplied inventory snapshot.
- Acceptance: unknown, stale, substituted, or ambiguous references fail closed; inventory snapshot identity is preserved in the plan.
- Checks: forged descriptor, mismatched fingerprint, absent identity, and partial inventory tests.

S2. Dependencies are declarative, explicit, and resolved deterministically.
- Acceptance: dependency identity and supported version constraints are validated; missing, incompatible, duplicate, and cyclic dependency graphs return structured failures; topological order is stable and dependencies precede dependents.
- Checks: exact/range constraints, missing dependency, incompatible version, self-cycle, multi-node cycle, diamond graph, and stable ordering tests.

S3. Inputs are validated and normalized against declarative schemas.
- Acceptance: supported primitive types are strict (notably bool is not integer/number); required inputs, defaults, enumerations, and numeric/string bounds are enforced; unknown input keys are rejected; normalized values are immutable and deterministic.
- Checks: required/default/type/enum/bounds/unknown-key and immutable normalized plan-value tests.

S4. Entrypoints resolve only through an explicitly supplied trusted registry.
- Acceptance: descriptor entrypoints are structured adapter/key references; arbitrary commands, paths, URLs, and undeclared adapter targets are rejected; no target is invoked.
- Checks: trusted target, unknown adapter, unknown key, malformed reference, and no-invocation tests.

S5. The resulting plan is immutable, traceable, and non-authorizing.
- Acceptance: plan records snapshot ID, root identity/version/fingerprint, deterministic dependency order, normalized inputs, entrypoint refs, permissions/effects, and resolver version. No authorization or execution state is represented as granted.
- Checks: immutable plan, stable plan ID, permissions/effects preservation, and API-boundary tests.

S6. Phase 2 preserves Phase 1 behavior and public compatibility.
- Acceptance: discovery/selection tests remain green; no external runtime dependency is introduced; the canonical skills registry remains the sole skills catalog.
- Checks: full existing test suite and documentation/README link checks.

## Design constraints

- Use Python standard library only and repository conventions.
- Use a documented, intentionally small stable-version constraint grammar: exact versions and comma-separated comparisons using `==`, `=`, `>=`, `>`, `<=`, `<`; no implicit latest-version selection, ranges with OR, wildcards, or network lookup.
- Version tokens used in dependency resolution must be stable `MAJOR.MINOR.PATCH` values; malformed version values fail closed.
- Dependency input values are supplied explicitly by capability ID; no implicit propagation or guessing between nodes.
- Entrypoint references identify an adapter and adapter-owned key, never a shell command or filesystem path.
- Keep resolver state operation-local and sort all externally visible collections.
- Do not implement authorization, execution lifecycle, retries, timeout, feedback, persistence, or runtime integration in this phase.

## Tasks

- [x] T1 — Inspect Phase 1 contracts, models, tests, ODD rules, and repository conventions
  - Spec: S1-S6
  - Route: ` .mentorkit/capabilities/runtime/`, `tests/test_capabilities.py`, `.mentorkit/odd/CONTRACT.md`
  - Commit: d349991a99cd74146181a080cd6fa2a355bd3f2f
- [x] T2 — Extend immutable descriptor models with dependency, input-schema, entrypoint, permission, and effect declarations
  - Spec: S2-S4
  - Route: ` .mentorkit/capabilities/runtime/models.py`
  - Commit: bc6123972a28d27eccf82f58082dcd5ee81a1408; ba7381bc2adba2f0df31ca8596b1d1512cae33f8; 4a2815aea22a5007bad754389617ba43016e4cd3; b3f0266528b596262aa8f8d5a0c9d474283d9cbc; d33ea35bbb41ae382646a1d35cba278e17b7d073
- [x] T3 — Implement strict version-constraint parsing and dependency graph resolution
  - Spec: S1-S2
  - Route: ` .mentorkit/capabilities/runtime/resolution.py`
  - Commit: 8818019fd6eff5a91f381f2709a3458470a21e00; acc5929ac2db29213289d641f740ddd044c28174; a08d0e22eae5935c770efa826317e6ab3299be10; aa75fca1a0663a59cadb785d27bff73b2793556a; fc8d78f6983f56389e3916b1492d007b8894dc3c; 5c2e74f5a09c827b46d207d21826030cff0ed816
- [x] T4 — Implement typed input validation, defaults, and immutable normalized values
  - Spec: S3
  - Route: ` .mentorkit/capabilities/runtime/resolution.py`
  - Commit: 8818019fd6eff5a91f381f2709a3458470a21e00; a76ed4bab166e4d946d8e4500bfec3e30103dd0c
- [x] T5 — Implement trusted entrypoint registry and immutable invocation plans
  - Spec: S4-S5
  - Route: ` .mentorkit/capabilities/runtime/resolution.py`
  - Commit: 8818019fd6eff5a91f381f2709a3458470a21e00
- [x] T6 — Add positive, negative, security-boundary, determinism, and regression tests
  - Spec: S1-S6
  - Route: `tests/test_capabilities.py`, `tests/test_capability_resolution.py`
  - Commit: 06a9ef210cabbe5f9b560fc8833ea719114b8bf4; e3e8ff71e1d8052aac667dd1246f608738c73230; f7784c26a18167e88de33a23df9df0baec88f55f; d63fa144a60c3088457665f355c4efb3e76b907b; 195383c897826d8b9444bc6f6ea0a863482995a6
- [x] T7 — Update package documentation, root README, and contract status/roadmap
  - Spec: S5-S6
  - Route: ` .mentorkit/capabilities/runtime/README.md`, ` .mentorkit/capabilities/runtime/CONTRACT.md`, `README.md`
  - Commit: 355f53b4c3780d05b2da0b961940f03b7bb0b2a0; 6da4f00544023be27dc8f45f4a6ac500d4653491; f787832fb502cf5072ea8f7db89ed253d237a796; 16dd20e3f8025bb817b22ec294196f691948582a; b2b286466a3ca6d9396ba566a6b1b14f7be800d8
- [x] T8 — Run CI, record evidence, and close the ODD work unit
  - Spec: S1-S6
  - Route: verification and this task

## Verification

- [x] S1 — exact inventory descriptor/fingerprint binding, stale selection rejection, and incomplete-inventory fail-closed behavior verified
- [x] S2 — exact/range constraints, invalid clauses, missing/incompatible dependencies, self/multi-node cycles, diamond deduplication, and stable topological order verified
- [x] S3 — strict scalar types, bool/int separation, required/default/enum/bounds, unknown inputs, and immutable plans verified
- [x] S4 — adapter/key allowlist, malformed command/path references, and callable-target rejection verified
- [x] S5 — immutable deterministic plans preserve snapshot, fingerprints, inputs, dependency order, permissions, effects, and resolver version; no authorization or execution state
- [x] S6 — Phase 1 regression suite remains green; standard-library-only implementation and canonical skill registry boundary preserved
- [x] Tests/checks: [GitHub Actions Platform Smoke Test run 46786464584](https://github.com/thewild001/MentorKit/actions/runs/46786464584) — 62 tests passed, 1 intentionally skipped; Ubuntu, macOS, and Windows smoke jobs passed
- [x] Regressions: existing PRD extractor and skill-registry checks passed; all six agent context-selection jobs and Windows selective installation passed

## Log

L1. User authorized Phase 2 on the existing isolated branch `feat/capability-system-contract`.
L2. Inspection confirms Phase 1 has immutable descriptors, discovery snapshots, deterministic selection, and a standard-library-only test suite. The current descriptor does not yet model dependencies, typed input schemas, entrypoints, permissions, or effects explicitly.
L3. Phase 2 adds dependency, typed-input, entrypoint, permission, and effect declarations while preserving legacy `required_inputs` behavior. Resolution produces a plan only; it does not authorize or execute.
L4. The first CI attempt exposed that the Phase 1 fingerprint serializer did not handle the new immutable declaration dataclasses. The fingerprint was made explicit and deterministic. CI run 46786266268 passed 60 tests (1 intentional skip) on Ubuntu, macOS, and Windows.
L5. Added explicit self-cycle and callable-target rejection regressions. Final CI run 46786464584 passed 62 tests (1 intentional skip); all Ubuntu, macOS, Windows, six agent context-selection, and Windows selective-installation jobs succeeded.
L6. README, package guide, and normative contract now describe Phases 1 and 2 accurately. No resolver behavior authorizes or invokes a capability.

## Delivery

- Status: complete
- Branch: `feat/capability-system-contract`
- PR: not created
- Merge: not authorized
- Next step: Phase 3 — execution interface, behind an explicit ODD authorization boundary.
