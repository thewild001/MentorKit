---
name: skill-registry
description: Descubre, clasifica y enruta capacidades de MentorKit usando el registro canónico de skills. Actívala cuando debas elegir una skill, resolver solapamientos o mantener el catálogo.
---

# Skill Registry

## Activation contract
Consulta el registro cuando una tarea pueda beneficiarse de una capacidad especializada, cuando haya varias skills candidatas o al crear, renombrar o retirar una skill. No es necesario listar el catálogo completo en cada interacción.

## Hard rules
- El registro canónico es `.mentor/skills/REGISTRY.md`.
- El registro apunta a rutas exactas; no inventes rutas ni nombres de skills.
- La descripción y los triggers ayudan a descubrir; la skill completa define la operación.
- ODD decide si una capacidad se usa y mantiene autorización, clasificación y scope.
- No cargues todas las skills por defecto: selecciona solo las pertinentes.
- Ante solapamiento, elige la skill de responsabilidad más específica y consulta ODD si hay conflicto de autoridad.
- El registro debe actualizarse junto con altas, cambios de nombre o retiros.
- No declares disponible una skill que no esté presente en el runtime actual.

## Routing workflow
1. Clasifica la necesidad del usuario y la fase ODD actual.
2. Busca por propósito y triggers, no solo por coincidencia literal del nombre.
3. Lee las candidatas completas cuando sus reglas puedan cambiar la ejecución.
4. Selecciona la mínima combinación que cubra la tarea.
5. Evita invocar capacidades redundantes o incompatibles.
6. Si falta una skill, continúa con el contrato ODD y las capacidades disponibles; no finjas su disponibilidad.
7. Al modificar el catálogo, valida que cada ruta del registry exista y que cada skill tenga metadatos válidos.

## Registry entry schema
Cada entrada contiene nombre exacto, descripción orientada a triggers, scope/área, ruta canónica y disponibilidad/runtime cuando aplique.

## Output contract
Indica la skill seleccionada y por qué solo cuando sea útil para la trazabilidad. Para mantenimiento, entrega las rutas y referencias validadas, y señala entradas obsoletas o ausentes.

## ODD lifecycle activation

**Primary phase:** PLAN / ROUTE, as a lightweight lookup when a specialized capability may materially help; **maintenance:** IMPLEMENT when adding, renaming, retiring, or redistributing skills.

The orchestrator may consult the registry index without loading this skill. Load the full skill only when routing is ambiguous, skills overlap, runtime availability must be reconciled, or the catalog itself is being maintained. Do not invoke it as a separate ceremony for every task and never load every listed skill.

The registry discovers capabilities; it does not decide authorization, task classification, or whether a capability is necessary. Those remain ODD decisions.
