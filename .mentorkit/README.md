# MentorKit Core

This directory is the single project-local container for MentorKit's shared artifacts and runtime-neutral components.

## Layout

| Path | Responsibility |
|---|---|
| `skills/` | Canonical reusable MentorKit skills and their registry |
| `odd/` | ODD contracts, knowledge, planning templates and durable task records |
| `capabilities/` | Python package for capability discovery, resolution, approval and host-side execution contracts |
| `catalog/capabilities/` | Explicit project-local JSON descriptors consumed by the read-only OpenCode MCP bridge |
| `constitution.template.md` | Template for project-specific engineering constitution |
| `install.json` | Installer-generated manifest describing selected agent contexts and source branch |

## Boundaries

- `.mentorkit/` is shared across installed agent contexts.
- Agent-specific adapters remain in their native locations, such as `.opencode/`, `.claude/`, `.cursor/`, `.agents/`, `.pi/` and `.github/`.
- Root entrypoint contracts such as `AGENTS.md` and `CLAUDE.md` remain at the project root because agents discover them there.
- The catalog contains declarative descriptors only. Trusted entrypoints and executable adapters remain host-owned; catalog discovery does not authorize or execute anything.
- The OpenCode Python virtual environment remains scoped to the OpenCode adapter. It is not shared with other runtimes.

Do not recreate the former root-level `odd/` or `capabilities/` directories, or the former `.mentor/` directory. New shared artifacts belong under this directory.
