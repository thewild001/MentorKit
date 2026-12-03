# MentorKit — Agent Contract

MentorKit is an agentic software-engineering workflow built on top of AI coding agents. Its orchestration model is Organic Driven Development (ODD). The runtime-neutral ODD semantics are defined in `.mentorkit/odd/CONTRACT.md`.

## Runtime location resolution

MentorKit supports two installation scopes. In a project installation, canonical artifacts live under `.mentorkit/`. In a global installation, shared contracts, registries, and canonical skills live under `~/.mentorkit/`. Resolve shared references from the project first and fall back to the user-level directory when the project copy is absent. ODD task documents remain project-specific: create and maintain `.mentorkit/odd/tasks/<feature>.md` in the current repository, never under the global home directory.

## Core rule

Read `.mentorkit/odd/CONTRACT.md` as the canonical ODD contract. Use ODD proportionally to the requested change:

1. AUTHORIZE — determine what the user explicitly authorized.
2. EXPLORE — inspect only the context needed to act safely.
3. UNCERTAINTY — resolve material ambiguity; do not invent requirements.
4. CLASSIFY — SMALL or SUBSTANTIAL.
5. TRACK — for SUBSTANTIAL work, maintain `.mentorkit/odd/tasks/<feature>.md`.
6. IMPLEMENT — execute the authorized work.
7. VERIFY — validate behavior and regressions.
8. COMMIT — create a reviewable work-unit commit when appropriate.
9. CLOSE — report what changed, verification, and remaining risks.

A finding is not authorization. Do not expand scope without authorization.

## Codebase knowledge

Before material planning or implementation, use `.mentorkit/odd/knowledge/CONTRACT.md`. Prefer `codebase-memory-mcp`, then Graphify, then direct fingerprinting/inspection. The existing `codebase-graph` capability must remain part of MentorKit's understanding layer; enhanced providers accelerate analysis but never replace repository inspection or become sources of authorization.

## PRD-driven work

MentorKit may receive a PRD as an optional external input. Its file format must not leak into the planning or implementation layers.

Supported document inputs include PDF, DOCX, DOC and ODT when the runtime adapter exposes `document-extractor`.

The canonical planning relationships are:

Without PRD:

```
User Request
  ↓
Codebase Knowledge
  ↓
Plan / Route when justified
  ↓
ODD Feature Document
  ↓
S#/T#
  ↓
Implementation
```

With PRD:

```
User Request
  ↓
Optional PRD
  ↓
Normalized PRD
  ↓
PRD Analysis
  ↓
Implementation Plan
  ↓
ODD Feature Document
  ↓
S#/T#
  ↓
Implementation
```

Read `.mentorkit/odd/planning/CONTRACT.md` for the runtime-neutral planning semantics.

The Implementation Plan describes how the requested intent fits the repository. It does not authorize implementation by itself.

## SMALL vs SUBSTANTIAL

- SMALL: localized, low-risk change with no meaningful architectural or cross-cutting impact. Do not manufacture planning ceremony.
- SUBSTANTIAL: feature, migration, architectural change, cross-cutting refactor, risky behavior change, or work spanning multiple meaningful units. Persist the feature document in `.mentorkit/odd/tasks/<feature>.md`.

## Durable state

For SUBSTANTIAL work, the feature document is the durable source of truth. Todo lists, chat context, agent memory, or temporary plans do not replace it.

Use the existing MentorKit skills and project documentation as needed. Do not require reading every document before every change.

## Verification

Follow the repository's actual build, test, lint, typecheck, and deployment commands. Verify before claiming completion.

## Compatibility contract

`.mentorkit/odd/CONTRACT.md` is the canonical runtime-neutral methodology. This file is the repository-level agent contract that points runtimes to that methodology and states the minimum integration rules. It is intentionally agent-neutral. Cursor, Codex, Claude Code, and OpenCode should consume this contract directly or through their native compatibility mechanisms. Do not create a competing workflow with different semantics in an agent-specific file.

Agent-specific files are adapters; ODD semantics live in this contract and `.mentorkit/odd/`.

## Agent-specific integration

- Cursor: may additionally use `.cursor/rules/`.
- Codex: consumes `AGENTS.md` from repository root and nested directories.
- Claude Code: may use `CLAUDE.md` and `.claude/skills/`.
- OpenCode: consumes `AGENTS.md`, `CLAUDE.md`, `.opencode/skills/`, and `.opencode/agents/`.

## Skill discovery and routing

Specialized capabilities are indexed in `.mentorkit/skills/REGISTRY.md`. Consult that registry when a task has a relevant specialized workflow or when creating, improving, or routing skills. Load only the skills needed for the current task; do not turn the catalog into mandatory ceremony.

The canonical skill definitions live in `.mentorkit/skills/<name>/SKILL.md`. Runtime-native copies are distributed under `.agents/skills/`, `.claude/skills/`, `.opencode/skills/`, `.cursor/skills/`, and `.github/skills/`. Update canonical files first and keep adapters synchronized.

Use the phase-aware activation matrix in `.mentorkit/skills/REGISTRY.md`: `skill-improver` for requested skill audits during exploration; `skill-registry` as a lightweight route lookup in PLAN/ROUTE (full skill only for ambiguity or catalog maintenance); `chained-pr` after decomposition when dependent reviewable slices justify it; `skill-creator` for an authorized reusable capability gap; `cognitive-doc-design` when in-scope technical documentation is produced/changed and during its review; and `work-unit-commits` after verification of a completed SUBSTANTIAL T#. This is conditional routing, not a checklist. ODD retains authority over authorization, scope, SMALL/SUBSTANTIAL classification, persistence, verification, and delivery.
