---
Status: complete
Type: refactor
Branch: `refactor/centralize-mentorkit-core`
Base: `main`
---

# Centralize MentorKit core artifacts

## Objective

Consolidate MentorKit's shared, project-local artifacts under a single hidden directory so installations have a predictable layout and runtime-neutral components are clearly separated from agent-specific adapters.

## Specifications

### S1 — Single shared core container

- Canonical skills move from `.mentor/skills/` to `.mentorkit/skills/`.
- ODD contracts, planning, knowledge and task records live under `.mentorkit/odd/`.
- The Python Capability System package lives under `.mentorkit/capabilities/`.
- Project-local JSON descriptors are kept separately under `.mentorkit/catalog/capabilities/`.
- The former root directories `.mentor/`, `odd/` and `capabilities/` are removed.

### S2 — Runtime import and catalog boundaries

- Python entrypoints add `.mentorkit/` to `sys.path` before importing the `capabilities` package.
- The OpenCode MCP bridge remains read-only and resolves its catalog from `.mentorkit/catalog/capabilities/`.
- The approval broker validates ODD references under `.mentorkit/odd/tasks/`.
- The descriptor catalog remains distinct from the Python package to avoid path and responsibility collisions.

### S3 — Installation parity

- POSIX and PowerShell bootstraps copy the contents of the shared core into the project's `.mentorkit/` directory.
- Re-running installation merges the core contents instead of creating a nested `.mentorkit/.mentorkit/`.
- The generated `.mentorkit/install.json` manifest is local and ignored by Git.
- Agent-specific adapters remain in their native directories.

### S4 — Documentation and reference integrity

- Root documentation, ODD task records, capability documentation, agent instructions, skills, tests, Makefile and CI use the new canonical paths.
- `.mentorkit/README.md` documents the core layout and its boundaries.
- The former root-level paths are not retained as compatibility directories.

### S5 — Automated verification

- Tests assert that legacy root directories are absent and required core artifacts exist.
- Cross-platform installation smoke tests cover Linux, macOS, Windows and all six agent context selections.

## Tasks

- [x] T1 — Define the target layout and keep the Python package separate from the JSON descriptor catalog.
- [x] T2 — Move canonical skills, ODD artifacts and the Capability System under `.mentorkit/`.
- [x] T3 — Update runtime imports, broker ODD path validation, catalog configuration and installer copy behavior.
- [x] T4 — Update documentation, agent adapters, tests, Makefile and CI path references.
- [x] T5 — Validate the final branch with cross-platform CI.

## Verification evidence

- GitHub Actions run [#47024003024](https://github.com/thewild001/MentorKit/actions/runs/47024003024): 10/10 jobs passed.
- Ubuntu, macOS and Windows each ran 180 tests: `OK (skipped=1)`.
- The single skip is the existing sample-dependent PRD test; the sample PRD was not supplied.
- Context-selection jobs for Claude, OpenCode, Codex, Cursor, Pi and VS Code passed.
- Windows selective installation passed.
- The expected negative test output for a nonexistent ODT file appears in logs; it is part of the test scenario, not a CI failure.

## Boundaries retained

- No agent-specific adapter was moved into the shared core.
- The OpenCode MCP bridge remains read-only.
- No real capability adapters or external execution effects were enabled.
- The operator-run Security Gate manual validation remains a separate outstanding task.
