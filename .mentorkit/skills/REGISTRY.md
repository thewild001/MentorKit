# MentorKit Skill Registry

Registro canónico de capacidades especializadas. ODD decide cuándo invocarlas; este índice solo permite descubrir y enrutar. No es necesario cargar todas las skills en cada tarea.

## Core orchestration

| Skill | Triggers / propósito | Scope | Canonical path |
|---|---|---|---|
| `skill-registry` | Descubrir, seleccionar, enrutar o mantener skills | Knowledge engineering | `.mentorkit/skills/skill-registry/SKILL.md` |
| `skill-creator` | Crear una nueva capacidad operativa reutilizable | Knowledge engineering | `.mentorkit/skills/skill-creator/SKILL.md` |
| `skill-improver` | Auditar o mejorar skills existentes | Knowledge engineering | `.mentorkit/skills/skill-improver/SKILL.md` |

## Engineering quality

| Skill | Triggers / propósito | Scope | Canonical path |
|---|---|---|---|
| `work-unit-commits` | Cerrar T#, crear commits atómicos, verificar trazabilidad | Engineering delivery | `.mentorkit/skills/work-unit-commits/SKILL.md` |

## Delivery management

| Skill | Triggers / propósito | Scope | Canonical path |
|---|---|---|---|
| `chained-pr` | Dividir un cambio sustancial en PRs dependientes y revisables | Pull request strategy | `.mentorkit/skills/chained-pr/SKILL.md` |

## Architecture intelligence

| Skill | Triggers / propósito | Scope | Canonical path |
|---|---|---|---|
| `archify` | Diagnóstico arquitectónico y diagramas trazables cuando Graphify y la exploración habitual no bastan; opcional y read-only | Architecture intelligence | `.mentorkit/skills/archify/SKILL.md` |

## Documentation

| Skill | Triggers / propósito | Scope | Canonical path |
|---|---|---|---|
| `cognitive-doc-design` | Crear o reestructurar documentación técnica | Documentation design | `.mentorkit/skills/cognitive-doc-design/SKILL.md` |

## ODD lifecycle routing matrix

| ODD phase | Skill | Activation condition | Do not activate when |
|---|---|---|---|
| AUTHORIZE | — | No specialist skill is selected before authorization is established. | Never use a skill to infer or expand authorization. |
| EXPLORE / UNCERTAINTY | `archify` | Solo cuando ciclos, acoplamiento, hotspots o una vista arquitectónica reduzcan incertidumbre material y Graphify no sea suficiente. Read-only; versión fijada. |
| PLAN / ROUTE | `archify` | Solo para comunicar una arquitectura objetivo o un flujo ya justificado; nunca como paso obligatorio. |
| EXPLORE / UNCERTAINTY | `skill-improver` | The user requested a skill audit, or authorized work explicitly includes skill quality/reconciliation. Audit is read-only by default. | Ordinary source-code review, debugging, or merely using a skill. |
| CLASSIFY | — | ODD classifies SMALL/SUBSTANTIAL itself. | No skill decides or overrides classification. |
| PLAN / ROUTE | `skill-registry` | Lightweight index lookup if a specialized capability may materially help. Load its full instructions only for ambiguous routing, overlap, runtime availability, or catalog maintenance. | Do not load as a ritual on every task or load the whole catalog. |
| PLAN / ROUTE | `chained-pr` | SUBSTANTIAL work has independently reviewable slices with real dependencies and staged integration reduces risk. | A large but cohesive change that is still reviewable as one PR; SMALL work. |
| PLAN / ROUTE | `skill-creator` | An authorized, repeatable capability gap has been identified and the user requests/expects a reusable skill. | One-off task instructions, unfamiliarity, or complexity alone. |
| IMPLEMENT | `cognitive-doc-design` | An authorized deliverable creates or materially restructures technical documentation, or changed behavior requires in-scope docs. | Code-only changes, trivial typo fixes, or docs outside scope. |
| IMPLEMENT | `skill-creator` | Implement an approved skill definition, registry entry, mirrors, and tests. | Before the need and authorization are established. |
| IMPLEMENT | `skill-improver` | Apply approved changes to audited skills and update registry/mirrors/tests. | Audit-only requests or unapproved recommendations. |
| VERIFY / REVIEW | `cognitive-doc-design` | Validate documentation accuracy, links, examples, and alignment with implemented behavior. | No documentation was changed or required. |
| COMMIT | `work-unit-commits` | A SUBSTANTIAL T# has passed applicable verification and is ready for an atomic commit. | Before verification, for each file/edit, or default SMALL work. |
| REVIEW / DELIVERY | `chained-pr` | Re-evaluate/maintain an already justified PR chain and its dependency order. | Single-PR delivery or automatic merge. |
| CLOSE | — | ODD reconciles tasks, evidence, commits, and delivery status. | Skills do not close the feature on ODD's behalf. |

### Routing invariants

1. ODD owns authorization, exploration, uncertainty, classification, scope, task persistence, verification depth, and closure.
2. The phase matrix is a decision aid, not a mandatory checklist. Skip every skill whose activation condition is not met.
3. A skill may be loaded earlier only when its documented read-only analysis is necessary to make the relevant routing decision.
4. `work-unit-commits` never authorizes push, PR creation, merge, or history rewriting.
5. `chained-pr` may plan read-only; external PR actions require the corresponding authorization.
6. `skill-creator` and `skill-improver` must update this registry, runtime mirrors, and relevant tests when catalog content changes.
7. Canonical files are authoritative; runtime directories are synchronized distributions. A missing runtime copy means the skill is unavailable there.
8. If several skills appear relevant, select the smallest set and execute them at their specified ODD phase; do not activate all candidates up front.

## Runtime distribution

- Codex / Pi: `.agents/skills/<name>/SKILL.md`
- Claude Code: `.claude/skills/<name>/SKILL.md`
- OpenCode: `.opencode/skills/<name>/SKILL.md`
- Cursor: `.cursor/skills/<name>/SKILL.md`
- VS Code Copilot: `.github/skills/<name>/SKILL.md`

Las copias runtime deben conservar el contenido canónico. No editar una copia directamente: modifica `.mentorkit/skills/` y sincroniza los adaptadores.
