# MentorKit artifacts

This directory is the canonical project-local home for MentorKit-managed artifacts and shared dependencies.

## Layout

```text
.mentorkit/
├── odd/                       # ODD contracts, planning, tasks and durable project state
├── capabilities/
│   ├── catalog/                # Declarative project capability descriptors (*.json)
│   └── runtime/                # Python capability control plane and Security Gate
├── skills/                     # Canonical agent-facing skills and routing registry
├── constitution.template.md   # Template used to initialize project constitution
└── install.json                # Generated installer metadata (selected contexts + branch)
```

## Capability types

MentorKit deliberately separates three concepts:

- **Runtime capabilities** are the trusted Python implementation under `capabilities/runtime/capabilities/`: discovery, selection, resolution, authorization, evidence and the constrained execution interface. This is implementation code, not a catalog of agent skills.
- **Catalog capabilities** are declarative JSON descriptors under `capabilities/catalog/`. They describe reusable operations, inputs, dependencies, permissions, effects and trusted adapter/key references. A descriptor is metadata, never executable authority.
- **Agent skills** are reusable instructions under `skills/`. Native copies are installed into the corresponding agent directories (for example `.opencode/skills/`, `.claude/skills/`, `.agents/skills/`). Skills are not automatically imported into the capability catalog.

ODD remains the orchestration and policy layer. Discovery, selection and resolution do not authorize execution. The OpenCode MCP bridge remains read-only; the foreground Security Gate broker owns human approval and the current executor integration is recording-only.

## Ownership

- Keep shared methodology and durable task state in `odd/`.
- Keep runtime implementation in `capabilities/runtime/capabilities/`; keep its user-facing docs and optional UI requirements in `capabilities/runtime/`.
- Keep project-authored capability descriptors in `capabilities/catalog/`.
- Keep canonical agent instructions in `skills/`; synchronize native agent copies separately.
- Keep agent-specific configuration at the repository root only where the client requires its native discovery path.
