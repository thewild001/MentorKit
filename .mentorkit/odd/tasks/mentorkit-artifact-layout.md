# mentorkit-artifact-layout

## Objective

Consolidate MentorKit-managed artifacts and shared runtime dependencies under `.mentorkit/`, removing the previous split between repository-root `.mentor/`, `odd/`, and `capabilities/` directories. Make the capability architecture explicit by separating executable runtime code, declarative capability descriptors, and agent-facing skills without breaking installers, imports, MCP discovery, or agent integrations.

## Specs

S1. All canonical ODD artifacts, skills, capability runtime code, capability descriptors, and MentorKit metadata are organized beneath `.mentorkit/`.
- Acceptance: no legacy root-level `.mentor/`, `odd/`, or `capabilities/` directory remains in the branch tree.
- Checks: inspect the recursive Git tree and validate installer smoke tests.

S2. Capability types remain distinct and have explicit ownership.
- Acceptance: Python implementation is in `.mentorkit/capabilities/runtime/capabilities/`; declarative descriptors belong in `.mentorkit/capabilities/catalog/`; canonical agent instructions belong in `.mentorkit/skills/`.
- Checks: runtime imports, OpenCode read-only MCP bridge, documentation and capability tests pass.

S3. Every moved runtime entrypoint and installer resolves the new paths.
- Acceptance: CLI, Python package imports, bootstrap scripts, OpenCode helper, runtime environment and ODD task creation use the canonical layout.
- Checks: Linux, macOS, Windows and selective-installation CI jobs pass.

S4. Documentation and verification instructions reflect the new layout.
- Acceptance: root README, canonical layout README, runtime docs, ODD references and CI smoke checks describe the new paths; PowerShell commands are valid PowerShell.
- Checks: inspect changed docs and run the full platform smoke workflow.

## Tasks

- [x] T1 — Inventory existing artifacts, consumers and runtime boundaries
  - Spec: S1, S2, S3
  - Route: repository tree, bootstrap scripts, OpenCode runtime, tests and agent adapters
  - Commit: branch history
- [x] T2 — Consolidate ODD, skills, constitution template and capability runtime under `.mentorkit/`
  - Spec: S1, S2
  - Route: `.mentorkit/odd/`, `.mentorkit/skills/`, `.mentorkit/capabilities/`
  - Commit: branch history
- [x] T3 — Separate runtime implementation, descriptor catalog and agent skills
  - Spec: S2
  - Route: `.mentorkit/capabilities/runtime/`, `.mentorkit/capabilities/catalog/`, `.mentorkit/skills/`
  - Commit: branch history
- [x] T4 — Update imports, installers, MCP configuration, tests and path references
  - Spec: S3
  - Route: `.opencode/`, `bootstrap.sh`, `bootstrap.ps1`, `tests/`, agent adapters
  - Commit: branch history
- [x] T5 — Synchronize documentation and cross-platform smoke checks
  - Spec: S4
  - Route: `README.md`, `.mentorkit/README.md`, runtime/ODD docs, `.github/workflows/platform-smoke.yml`
  - Commit: branch history

## Verification

- [x] S1 — Recursive branch tree contains no root-level `.mentor/`, `odd/` or `capabilities/` directories; canonical artifacts are under `.mentorkit/`.
- [x] S2 — Runtime package, descriptor catalog and canonical agent skills are physically separated; automated capability and read-only MCP checks pass.
- [x] S3 — Bootstrap, native runtime, ODD task creation, MCP bridge and selective installation pass on supported CI platforms.
- [x] S4 — README and runtime instructions updated, including PowerShell-specific Security Gate invocation.
- [x] Tests/checks: GitHub Actions [run 47035156023](https://github.com/thewild001/MentorKit/actions/runs/47035156023) — 10/10 jobs successful; Ubuntu, macOS and Windows each ran 179 tests with one expected skip (`test_sample`, no sample PRD supplied).
- [x] Regressions: no failures in the final verified workflow run.

## Log

L1. User request: move the contents of `.mentor` into `.mentorkit`, move `odd` into `.mentorkit`, and move the root `capabilities` directory into `.mentorkit`, ensuring no references are left behind.
L2. Architecture decision: keep `.mentorkit/` as the project-local container; distinguish executable runtime capabilities, declarative descriptors, and agent skills instead of treating them as one category.
L3. CI exposed path regressions during migration; package import paths, helper scripts, smoke assertions and a CLI test fixture were corrected before the final successful run.
L4. Code and cross-platform validation commit: `5dc1b7620689c35616516adf86113e884c26e032`; subsequent commits only record this completed work in ODD.

## Delivery

- Status: completed — awaiting PR review
- Branch: `refactor/mentorkit-artifact-layout`
- Review candidate: PR #17 — https://github.com/thewild001/MentorKit/pull/17
- Next step: review the branch diff against `main`; do not merge until the PR checks and review are accepted.
