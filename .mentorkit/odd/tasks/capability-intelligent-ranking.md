# Capability Intelligent Ranking

- Status: complete
- Phase: 6 — Intelligent ranking
- Branch: `feat/capability-system-contract`
- Parent work: `.mentorkit/odd/tasks/capability-evidence-feedback.md`
- Base commit: `b8b226ed35bf111d789fafdf4b4e1f667ed41281`
- Scope: optional contextual ranking, capability-targeted feedback aggregation, deterministic score explanations, and regression tests.

## Objective

Improve candidate ordering with explicit, bounded contextual signals and verified feedback while preserving deterministic hard eligibility filters and the separation between ranking, trust, policy, authorization, and execution.

## Architectural decisions

1. Existing execution-level feedback remains valid and is excluded from capability-specific ranking unless it explicitly targets one capability in that execution.
2. Capability-targeted feedback must reference a capability present in the execution's persisted terminal evidence. The target is included in the feedback hash-chain payload.
3. Ranking consumes only verified, aggregated category counts. Raw rationales, actor identifiers, and arbitrary feedback text never enter the selector.
4. Contextual preferences are explicit request data (initially preferred tags) and provide a bounded additive score only.
5. Lexical query matching and all existing hard eligibility checks remain mandatory. Ranking signals cannot create candidates, restore excluded candidates, authorize, or execute.
6. Ranking uses deterministic integer/fixed-point arithmetic, stable tie-breakers, and explicit score reasons. Feedback influence is bounded and smoothed; unsafe feedback is a stronger negative signal but never a hard exclusion.
7. Empty/missing feedback or context preserves the current selection order and behavior.
8. No online learning, automatic policy changes, descriptor mutation, external service, or runtime adapter is in scope.

## Non-goals

- No machine-learning model, embeddings, network access, or nondeterministic inference.
- No automatic trust, eligibility, permissions, policy, authorization, or execution changes.
- No ranking based on execution-level feedback that does not name a capability.
- No raw feedback text or actor data in ranking profiles.
- No changes to canonical skills or runtime adapters.

## Acceptance criteria

- [x] E1 — Feedback records optionally identify a capability and validate it against the referenced execution evidence.
- [x] E2 — Feedback schema migration preserves existing databases and verifies legacy and new hash-chain records.
- [x] E3 — Evidence store exposes verified, immutable aggregate feedback signals by capability; execution-level feedback is excluded.
- [x] E4 — Selection requests support explicit preferred tags without changing hard eligibility.
- [x] E5 — Ranking profile is immutable, validated, versioned, and contains aggregate counts only.
- [x] E6 — Scoring is deterministic, integer-based, bounded, smoothed, and explainable.
- [x] E7 — Feedback cannot create or remove eligible candidates, alter authorization, or mutate descriptors/policy.
- [x] E8 — No-feedback/no-context behavior remains backward-compatible.
- [x] E9 — Tests cover migration, tampering, invalid targets, aggregation, bounds, tie-breaks, and eligibility isolation.
- [x] E10 — Contract, package guide, root README, and this ODD task are consistent.

## Tasks

- [x] T1 — Inspect existing selection, evidence, and model contracts; finalize compatibility design.
- [x] T2 — Add backward-compatible capability-targeted feedback and database migration.
- [x] T3 — Add verified feedback aggregation and immutable ranking profile.
- [x] T4 — Add explicit contextual preferences and deterministic explainable scoring.
- [x] T5 — Add adversarial and regression tests.
- [x] T6 — Update capability contract, package guide, and root README.
- [x] T7 — Run cross-platform CI and inspect the final diff.
- [x] T8 — Record evidence and close this ODD task.

## Verification evidence

- Final CI and implementation commit SHAs will be recorded before closure.
