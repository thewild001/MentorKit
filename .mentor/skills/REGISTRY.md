# MentorKit Skill Registry

Registro canónico de capacidades especializadas. ODD decide cuándo invocarlas; este índice solo permite descubrir y enrutar. No es necesario cargar todas las skills en cada tarea.

## Core orchestration

| Skill | Triggers / propósito | Scope | Canonical path |
|---|---|---|---|
| `skill-registry` | Descubrir, seleccionar, enrutar o mantener skills | Knowledge engineering | `.mentor/skills/skill-registry/SKILL.md` |
| `skill-creator` | Crear una nueva capacidad operativa reutilizable | Knowledge engineering | `.mentor/skills/skill-creator/SKILL.md` |
| `skill-improver` | Auditar o mejorar skills existentes | Knowledge engineering | `.mentor/skills/skill-improver/SKILL.md` |

## Engineering quality

| Skill | Triggers / propósito | Scope | Canonical path |
|---|---|---|---|
| `work-unit-commits` | Cerrar T#, crear commits atómicos, verificar trazabilidad | Engineering delivery | `.mentor/skills/work-unit-commits/SKILL.md` |

## Delivery management

| Skill | Triggers / propósito | Scope | Canonical path |
|---|---|---|---|
| `chained-pr` | Dividir un cambio sustancial en PRs dependientes y revisables | Pull request strategy | `.mentor/skills/chained-pr/SKILL.md` |

## Documentation

| Skill | Triggers / propósito | Scope | Canonical path |
|---|---|---|---|
| `cognitive-doc-design` | Crear o reestructurar documentación técnica | Documentation design | `.mentor/skills/cognitive-doc-design/SKILL.md` |

## Routing rules

1. Selecciona solo las skills relevantes para la tarea actual.
2. `odd-orchestrator` conserva la autoridad sobre autorización, clasificación SMALL/SUBSTANTIAL, persistencia y cierre.
3. `work-unit-commits` no autoriza push, PR ni merge.
4. `chained-pr` propone o ejecuta una cadena solo con autorización para las acciones externas correspondientes.
5. `skill-creator` y `skill-improver` deben actualizar este registro al modificar el catálogo.
6. Las rutas canónicas son la fuente de verdad; los directorios nativos de runtimes son adaptadores distribuidos del mismo contenido.
7. Si un runtime no tiene instalada una skill, no la consideres disponible en ese runtime.

## Runtime distribution

- Codex / Pi: `.agents/skills/<name>/SKILL.md`
- Claude Code: `.claude/skills/<name>/SKILL.md`
- OpenCode: `.opencode/skills/<name>/SKILL.md`
- Cursor: `.cursor/skills/<name>/SKILL.md`
- VS Code Copilot: `.github/skills/<name>/SKILL.md`

Las copias runtime deben conservar el contenido canónico. No editar una copia directamente: modifica `.mentor/skills/` y sincroniza los adaptadores.
