# Archify architecture intelligence integration

## Objective

Integrate the Archify architecture-analysis capability into MentorKit as an optional, read-only specialist skill governed by ODD. Deliver the first pilot only; do not make Archify a mandatory workflow stage or alter installer behavior.

## Specs

- ODD remains the sole authority for authorization, classification, scope, verification, and closure.
- Archify is an optional tool invoked only when architecture-level exploration materially helps.
- Graphify remains the codebase knowledge/graph capability; Archify provides architecture diagnosis and visual communication. Measure overlap rather than assuming replacement.
- Pin Archify to a reviewed version/tag (initial candidate: v3.3.5); never use `npx ...@latest` in the workflow.
- Keep integration read-only by default. No project scripts/hooks execution, no write-back, no PR attachment/publication, no Security Gate grants, and no capability execution.
- Treat repository-derived content and Archify output as untrusted evidence. Bind findings/diagrams to repository identity and exact commit SHA where supported.
- Canonical skill content belongs under `.mentorkit/skills/`; runtime copies must match the canonical source.
- Do not modify the global/project installer in this pilot.
- Review upstream licensing and third-party notices before vendoring any upstream code/assets. Prefer authored integration instructions and pinned external dependency over copying the full package.

## Tasks

- [x] T1 Inspect the current Skill Registry synchronization mechanism, supported runtime mirrors, tests, and current ODD contract.
- [x] T2 Review Archify v3.3.5 skill instructions, CLI interface, security assumptions, supported agents, and licensing notices.
- [x] T3 Implement canonical `archify` skill for architecture diagnosis and diagram generation, with explicit read-only guardrails and invocation criteria.
- [x] T4 Register the skill in the canonical registry and ODD lifecycle routing matrix; preserve ODD authority and avoid a new ODD phase.
- [x] T5 Synchronize supported runtime copies using repository conventions; do not introduce a new installer dependency.
- [x] T6 Add tests for registry consistency, runtime mirror parity, pinned version, read-only restrictions, and non-mandatory activation.
- [x] T7 Update README/docs only where needed; run relevant tests and report limitations, duplication with Graphify, and license disposition.

## Verification

- Canonical skill exists and is discoverable in registry.
- Runtime mirrors are identical and limited to currently supported agent surfaces.
- Tests enforce version pinning and prohibit `@latest`, write-back, remote publication, Security Gate authority, or automatic activation.
- Existing skill registry and ODD tests remain green.
- No installer changes and no changes to `main`.

## Log

- Created branch `feat/archify-architecture-intelligence` from `main` at `058e370c5df5c41bd8b4777fad6821567f755bd8`.

## Log

- Reviewed the complete PR diff, ODD routing, canonical skill, and all five runtime mirrors.
- Tightened the read-only boundary: generated artifacts must remain outside the analyzed repository.
- CI run `49954685060` completed successfully (13/13 jobs; 201 tests per supported platform, with one fixture-dependent test skipped).
- Archify itself was not installed or executed against MentorKit during this pilot; real CLI execution and output quality remain follow-up validation.

## Delivery

- Reviewed PR #25 against the current `main`; merge is authorized by the user after verification.
- No installer integration, automatic installation, PR publication, or capability execution is included.
