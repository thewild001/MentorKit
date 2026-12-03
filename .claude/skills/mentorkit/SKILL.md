---
name: mentorkit
description: Apply MentorKit's Organic Driven Development workflow proportionally to software engineering changes.
compatibility: Claude Code
---

# MentorKit ODD

Resolve shared contracts from the project `.mentorkit/` directory when present; otherwise use the global `~/.mentorkit/` installation. Keep ODD task documents local to the current project under `.mentorkit/odd/tasks/`, even when this skill was installed globally.

The canonical runtime-neutral contract is `.mentorkit/odd/CONTRACT.md`; `AGENTS.md` is the repository-level agent contract.

Use this skill when the task requires MentorKit's engineering workflow:
1. Determine authorization.
2. Explore relevant context.
3. Resolve material uncertainty.
4. Classify SMALL or SUBSTANTIAL.
5. For SUBSTANTIAL work, maintain `.mentorkit/odd/tasks/<feature>.md`.
6. Implement only the authorized scope.
7. Verify before completion.
8. Commit reviewable work units when appropriate.
9. Close with status, verification, and risks.

Do not duplicate or redefine ODD semantics in Claude-specific instructions.

## Specialized capabilities

Discover optional capabilities in ` .mentorkit/skills/REGISTRY.md`. Load only those relevant to the task. ODD remains authoritative for authorization, scope, proportionality, verification, and delivery. The canonical definitions are under ` .mentorkit/skills/<name>/SKILL.md`.
