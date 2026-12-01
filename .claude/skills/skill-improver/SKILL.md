---
name: skill-improver
description: Audita y mejora skills existentes para corregir triggers ambiguos, redundancias, contradicciones, instrucciones no verificables y deriva respecto a ODD. Actívala cuando se solicite revisar o evolucionar skills.
---

# Skill Improver

## Activation contract
Usa esta capacidad para evaluar una o varias skills existentes. La auditoría por sí sola es read-only; solo modifica archivos cuando el usuario autoriza la mejora.

## Hard rules
- No cambies el propósito de una skill sin autorización.
- Evalúa activación, límites, seguridad, secuencia, salida y referencias.
- Identifica contradicciones entre skills y contratos superiores.
- No optimices por longitud a costa de perder condiciones importantes.
- No añadas pasos rituales sin beneficio verificable.
- Conserva compatibilidad de nombres y rutas salvo migración autorizada.
- Actualiza el registry y las pruebas cuando cambie una skill.
- No declares una mejora correcta sin comparar el antes/después y validar referencias.

## Audit dimensions
1. Discoverability: nombre, descripción y triggers identificables.
2. Scope: responsabilidad única, exclusiones y límites explícitos.
3. Authority: no sobrepasa ODD ni permisos del runtime.
4. Operability: pasos accionables y decisiones resolubles.
5. Evidence: criterios y salidas verificables.
6. Consistency: sin duplicación ni contradicción con contratos o skills.
7. Maintainability: referencias estables y baja carga de actualización.

## Workflow
1. Lee la skill completa y su contexto de invocación.
2. Consulta registry, contratos ODD y skills relacionadas.
3. Clasifica hallazgos por severidad: blocker, major, minor, suggestion.
4. Para una revisión read-only, entrega hallazgos con evidencia y propuesta.
5. Si hay autorización para modificar, aplica cambios mínimos y coherentes.
6. Actualiza índice, referencias y tests afectados.
7. Relee la skill completa y valida frontmatter, rutas, triggers y reglas.
8. Resume cambios y riesgos residuales.

## Output contract
Entrega hallazgos priorizados y evidencia. Si modificas, incluye diff conceptual, rutas, validaciones y cualquier cambio de activación o compatibilidad.

## ODD lifecycle activation

**Primary phase:** EXPLORE / UNCERTAINTY during a requested skill audit, before planning any authorized skill changes; **execution:** IMPLEMENT only after modification is authorized.

Activate when the user asks to review, diagnose, improve, refactor, or reconcile one or more existing skills, or when registry/contract maintenance explicitly includes skill quality. Do not invoke it for ordinary application-code review or merely because a skill was used.

An audit is read-only by default. Report prioritized findings first; modify only within the user's authorized scope, then update registry, runtime mirrors, and relevant tests.
