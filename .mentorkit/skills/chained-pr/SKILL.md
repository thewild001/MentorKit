---
name: chained-pr
description: Diseña una secuencia de pull requests dependientes para cambios grandes, preservando revisabilidad, orden de integración y trazabilidad. Actívala cuando un cambio sustancial no pueda revisarse razonablemente como un único PR.
---

# Chained Pull Requests

## Activation contract
Usa esta capacidad cuando el cambio abarque capas o unidades separables que puedan integrarse de forma incremental. No dividas automáticamente todo PR grande: el tamaño es una señal, no un umbral universal.

## Hard rules
- La división debe preservar dependencias y permitir revisar cada slice con sentido.
- Cada PR debe tener un propósito, alcance, pruebas y criterio de aceptación claros.
- No crees PRs vacíos, artificiales o con dependencias circulares.
- No afirmes que un PR está listo si su base o diff no corresponden a la secuencia descrita.
- La política del repositorio y la autorización del usuario prevalecen.
- Abrir, actualizar, marcar ready, mergear o cerrar PRs son acciones externas; requiere autorización adecuada.
- Nunca hagas merge automático de toda la cadena.

## Workflow
1. Inspecciona diff, módulos afectados, dependencias y riesgos.
2. Decide si un solo PR sigue siendo comprensible. Considera cohesión, pruebas, ownership y capacidad de rollback.
3. Si se justifica, diseña slices verticales o por dependencia, no por conteo arbitrario de líneas.
4. Ordena la cadena: cada PR posterior parte de la rama del anterior cuando exista dependencia real.
5. Para cada slice define objetivo, archivos/límites, pruebas, dependencias, riesgos y condición de integración.
6. Mantén nombres y descripción que indiquen la relación 1/N, 2/N, etc., sin ocultar dependencias.
7. Tras integrar un PR, actualiza la base del siguiente y verifica que el diff no incluya cambios ya integrados.
8. Si una dependencia cambia, reevalúa toda la cadena antes de continuar.

## Decision gates
- Un PR único es preferible cuando el cambio es cohesivo y revisable.
- Una cadena es preferible cuando slices independientes reducen riesgo o permiten feedback temprano.
- Si el hosting o el runtime no permite automatizar la cadena, documenta el plan manual; no simules acciones.

## Output contract
Entrega el orden de PRs, rama base/cabeza prevista, objetivo de cada slice, dependencias, pruebas y estado. Distingue PR propuesto de PR realmente creado.

## ODD lifecycle activation

**Primary phase:** PLAN / ROUTE, after the authorized work has been explored and decomposed, but before creating delivery branches or pull requests.

Activate only when a SUBSTANTIAL change has multiple cohesive, independently reviewable slices with real dependency ordering, or when staged integration materially reduces review or integration risk. A large but cohesive change is not sufficient by itself; prefer one PR when it remains understandable and safely reviewable.

This skill may be used read-only to propose a chain. Creating/updating PRs or merging remains subject to explicit authorization and repository policy. Do not invoke it during ordinary implementation or for a single localized fix.
