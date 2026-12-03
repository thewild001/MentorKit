# Unified MentorKit Core Layout

Status: complete

## Objective

Consolidate MentorKit-owned artifacts and runtime dependencies under a single hidden project directory, `.mentorkit/`, while preserving native agent entrypoints and eliminating active references to the previous root-level locations.

## Specs

S1. **Single canonical core:** ODD, the Capability System, canonical skills, local capability catalog, and shared runtime dependencies live under `.mentorkit/`.
- Acceptance: no root-level `odd/`, `capabilities/`, or `.mentor/` directories remain.
- Checks: inspect the repository tree and validate installer output.

S2. **Native adapter boundary:** agent-specific adapters and entrypoints remain in their native root locations.
- Acceptance: `.opencode/`, `.agents/`, `.claude/`, `.cursor/`, `.github/`, `.pi/`, `AGENTS.md`, and `CLAUDE.md` continue to be discovered by their runtimes.
- Checks: run context-selection and cross-platform installation workflows.

S3. **Runtime consolidation:** the Python virtual environment, dependency manifests, lock file, and runtime state are stored under `.mentorkit/runtime/`.
- Acceptance: no active installer or launcher depends on `.opencode/.mentorkit/`.
- Checks: verify install, runtime validation, Python wrapper, and clean targets.

S4. **Capability namespace separation:** executable Python modules live in `.mentorkit/capabilities/`; user/project JSON descriptors live in `.mentorkit/catalog/capabilities/`.
- Acceptance: source code and descriptor data do not share a directory.
- Checks: test MCP discovery, approval broker, descriptor resolution, and manual procedure paths.

S5. **Reference integrity:** docs, contracts, tests, workflows, installer scripts, and runtime skill mirrors use the new canonical paths.
- Acceptance: runtime skill mirrors match canonical definitions; broker validates ODD tasks under `.mentorkit/odd/tasks/`.
- Checks: automated tests and repository-wide reference audit.

## Tasks

- [x] T1 — Move `.mentor/`, `odd/`, and root `capabilities/` into `.mentorkit/`.
  - Spec: S1
  - Route: repository tree and canonical documentation
  - Commit: recorded in branch history
- [x] T2 — Move Python runtime, dependency manifests, lock file, and runtime state to `.mentorkit/runtime/`.
  - Spec: S3
  - Route: `.opencode/mentorkit.py`, shell wrappers, Makefile, `.gitignore`
  - Commit: recorded in branch history
- [x] T3 — Update installers, MCP imports, broker/catalog paths, tests, agent adapters, skills, and documentation.
  - Specs: S2, S4, S5
  - Route: bootstrap scripts, OpenCode entrypoints, tests, workflows, README and contracts
  - Commit: recorded in branch history
- [x] T4 — Complete final cross-platform CI verification for the final branch head.
  - Specs: S1–S5
  - Route: GitHub Actions `platform-smoke.yml`
  - Commit: pending

## Verification

- [x] Repository tree contains the new `.mentorkit/` core and no old root-level `odd/`, `capabilities/`, or `.mentor/` directories.
- [x] Ubuntu test suite: 179 tests, one expected sample-dependent skip.
- [x] Agent context-selection and Windows selective-installation jobs passed.
- [x] Final Ubuntu, macOS, and Windows jobs pass on the final branch head: 179 tests per platform, one expected sample-dependent skip; all 10 workflow jobs passed.

## Log

L1. Consolidated the shared core under `.mentorkit/`, including ODD, capabilities, canonical skills, and local catalog.
L2. Moved the Python environment and dependency locks from the OpenCode adapter directory to `.mentorkit/runtime/`.
L3. Updated Python import roots, broker ODD-task containment, catalog defaults, installers, test fixtures, agent adapters, skill mirrors, workflows, and documentation.
L4. Kept legacy OpenCode runtime paths only in ignore/cleanup rules so existing installations do not accidentally commit orphaned virtual environments.
L5. Final branch-head GitHub Actions run [#470328](https://github.com/thewild001/MentorKit/actions/runs/47032846062) passed all 10 jobs; Ubuntu, macOS, and Windows each ran 179 tests with one expected sample-dependent skip.

## Delivery

- Status: complete
- Branch: refactor/mentorkit-unified-layout
- Review candidate: ready for review
- Next step: review the branch diff before opening a PR
