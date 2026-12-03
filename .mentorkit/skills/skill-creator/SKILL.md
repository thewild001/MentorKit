---
name: skill-creator
description: Crea skills operativas de MentorKit con contratos de activación, reglas, flujo, gates y salidas verificables. Actívala cuando se solicite una nueva skill o una capacidad reutilizable de agente.
---

# Skill Creator

## Activation contract
Usa esta capacidad cuando el usuario autorice crear una skill nueva o extraer una capacidad repetible. Antes de escribir, inspecciona skills existentes, el registro y los contratos ODD para evitar duplicación.

## Hard rules
- Una skill es un contrato operativo activable, no un artículo general ni un prompt vago.
- Define cuándo se activa y cuándo no.
- Conserva la autoridad de ODD: una skill no concede permisos ni amplía alcance.
- No dupliques contratos canónicos; referencia sus rutas.
- Usa nombres kebab-case, frontmatter válido y una ruta estable.
- Mantén la skill enfocada en una capacidad; delega a otras skills cuando sea mejor que duplicar.
- No copies reglas específicas de un proveedor o repositorio externo sin adaptación explícita.
- Incluye límites, decisiones de escalamiento y un contrato de salida.

## Workflow
1. Identifica la necesidad repetible, sus usuarios y el resultado esperado.
2. Busca capacidades equivalentes y posibles solapamientos en el registry.
3. Define triggers positivos y exclusiones.
4. Escribe reglas duras, entradas, decisiones, pasos y criterios de finalización.
5. Define qué hacer ante falta de evidencia, permisos o herramientas.
6. Añade referencias solo a documentos existentes y rutas exactas.
7. Registra la skill en el índice canónico con su scope y ruta.
8. Añade pruebas de estructura y validación de referencias cuando la infraestructura lo permita.
9. Revisa la skill contra ODD y otras skills para detectar contradicciones.

## Required structure
Cada skill debe incluir:
- YAML frontmatter: `name` y `description` con triggers concretos.
- Activation contract.
- Hard rules.
- Workflow.
- Decision gates cuando existan decisiones.
- Output contract.
- References cuando sean necesarias.

## Output contract
Reporta nombre, ruta, problema que resuelve, triggers, exclusiones, referencias y pruebas. No declares registrada una skill hasta actualizar el registry.

## ODD lifecycle activation

**Primary phase:** PLAN / ROUTE when exploration identifies a repeatable capability gap and the user has authorized creating a reusable skill; **execution:** IMPLEMENT the skill and its registry/tests.

Activate only for an explicit request to create a skill or an authorized decision to extract a genuinely reusable workflow. Do not create a skill merely because one task is unfamiliar, complex, or could benefit from a one-off instruction. Check for an existing capability first.

A proposal or design can be produced read-only when requested, but writing files requires change authorization. Register and distribute the skill before declaring it available to runtimes.
