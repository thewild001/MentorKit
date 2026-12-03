---
name: mentorkit
description: Apply MentorKit's Organic Driven Development workflow proportionally to software engineering changes.
compatibility: Pi, Codex, and compatible Agent Skills runtimes
---

# MentorKit ODD

Resolve shared contracts from the project `.mentorkit/` directory when present; otherwise use the global `~/.mentorkit/` installation. Keep ODD task documents local to the current project under `.mentorkit/odd/tasks/`, even when the workflow skill itself was installed globally.

The canonical runtime-neutral contract is `.mentorkit/odd/CONTRACT.md`; `AGENTS.md` is the repository-level agent contract.

Use ODD proportionally:
AUTHORIZE → EXPLORE → UNCERTAINTY → CLASSIFY → TRACK → IMPLEMENT → VERIFY → COMMIT → CLOSE.

For SUBSTANTIAL work, persist the durable feature document in `.mentorkit/odd/tasks/<feature>.md`. Do not expand scope without authorization and verify before claiming completion.

## Specialized capabilities

Discover optional capabilities in ` .mentorkit/skills/REGISTRY.md`. Load only those relevant to the task. ODD remains authoritative for authorization, scope, proportionality, verification, and delivery. The canonical definitions are under ` .mentorkit/skills/<name>/SKILL.md`.
