---
name: cognitive-doc-design
description: Diseña y revisa documentación técnica para maximizar comprensión, orientación y toma de decisiones. Actívala al crear o reestructurar README, guías, ADR, planes, documentación de API o documentos extensos.
---

# Cognitive Documentation Design

## Activation contract
Usa esta capacidad cuando la tarea cree, revise o reorganice documentación cuyo propósito sea explicar un sistema, guiar una operación o facilitar una decisión. Para cambios triviales de texto, no la invoques.

## Hard rules
- Escribe para una audiencia y una tarea identificables; no para demostrar exhaustividad.
- Presenta primero el modelo mental, el propósito y la ruta de lectura.
- Distingue hechos observados, inferencias, decisiones confirmadas y propuestas.
- No inventes comandos, opciones, rutas, capacidades ni garantías.
- Evita duplicar la fuente canónica: enlaza y resume.
- Mantén los ejemplos ejecutables y coherentes con el estado real del repositorio.
- La documentación no puede ampliar el alcance autorizado ni sustituir pruebas.

## Workflow
1. Identifica lector, objetivo, contexto previo y acción esperada.
2. Determina el tipo de documento: referencia, tutorial, how-to, explicación, decisión o visión general.
3. Ordena el contenido por preguntas del lector: qué es, por qué importa, cómo funciona, cómo se usa y cómo se verifica.
4. Divide conceptos, procedimientos y referencia; evita mezclarlos en una secuencia larga.
5. Usa títulos orientados a tareas, ejemplos mínimos y tablas solo cuando faciliten comparación.
6. Añade prerequisitos, resultados esperados, fallos conocidos y recuperación cuando sean relevantes.
7. Comprueba enlaces, nombres, comandos, rutas y compatibilidad contra el repositorio.
8. Elimina redundancias y afirmaciones sin evidencia.

## Decision gates
- README: prioriza propuesta de valor, inicio rápido, capacidades, arquitectura, compatibilidad y contribución.
- Runbook: prioriza prerequisitos, pasos ordenados, señales de éxito, rollback y escalamiento.
- ADR: registra contexto, decisión, alternativas, consecuencias y estado.
- API/reference: prioriza exactitud, tipos, restricciones y ejemplos verificables.

## Output contract
Entrega el documento completo o el diff solicitado. Resume audiencia, estructura y verificaciones relevantes. Señala explícitamente cualquier dato que no pudo verificarse.

## ODD lifecycle activation

**Primary phase:** IMPLEMENT when documentation is an authorized deliverable or when an implementation changes user/developer-facing behavior that requires documentation. **Secondary phase:** VERIFY/REVIEW to validate the resulting docs against the implemented behavior.

Activate when creating or materially restructuring README files, guides, ADRs, runbooks, API references, architecture docs, or an ODD plan. Do not activate for code-only work, typo-only edits, or a one-line factual correction that needs no structural judgment. If a document is not in scope, do not create or update it merely because this skill is available.

The ODD orchestrator decides whether documentation is required; this skill governs its quality once that decision is made.
