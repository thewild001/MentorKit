# high-priority-skills

## Objective

Integrar en MentorKit las seis capacidades de skills priorizadas a partir de Gentleman AI: diseño cognitivo de documentación, commits por unidad de trabajo, PRs encadenados, creación y mejora de skills, y registro/descubrimiento de skills. Mantener ODD como único orquestador y evitar divergencia entre runtimes.

## Specs

S1. Las seis skills prioritarias existen como capacidades operativas propias de MentorKit, con activación, reglas, pasos, límites y contrato de salida.
- Acceptance: cognitive-doc-design, work-unit-commits, chained-pr, skill-creator, skill-improver y skill-registry tienen documentación completa y coherente con ODD.
- Checks: revisar frontmatter, triggers, rutas de referencias y consistencia de contratos.

S2. Las skills tienen una fuente canónica y se exponen mediante adaptadores compatibles con los agentes soportados.
- Acceptance: no hay copias con semántica divergente; cada runtime soportado recibe las skills por su mecanismo nativo o una explicación explícita de limitación.
- Checks: inspección de instaladores, manifiestos, adaptadores y smoke tests.

S3. ODD delega a estas capacidades cuando el trabajo lo justifica, sin convertirlas en pasos obligatorios para cambios SMALL.
- Acceptance: ODD conserva proporcionalidad, autorización, límites de alcance y control humano de push/PR/merge.
- Checks: revisión de .mentorkit/odd/CONTRACT.md, AGENTS.md y skill odd-orchestrator.

S4. La documentación de usuario y el instalador reflejan la nueva distribución.

S5. Cada skill se activa en una fase ODD explícita, con condiciones positivas y exclusiones.
- Acceptance: el registro define una matriz fase→skill→condición/no activación; ODD Contract, orchestrator y AGENTS aplican la misma semántica; cada skill documenta su fase primaria.
- Checks: pruebas de contrato para la matriz, secciones de activación y mirrors sincronizados.
- Acceptance: README, estructura del repositorio e instaladores describen correctamente las capacidades y su disponibilidad.
- Checks: ejecutar pruebas disponibles de instalador y platform smoke.

## Tasks

- [x] T1 — Auditar distribución actual de skills, runtimes, instaladores y pruebas.
  - Spec: S1,S2,S4
  - Route: .agents/, .claude/, .cursor/, .opencode/, .pi/, bootstrap.sh, bootstrap.ps1, .opencode/
  - Commit: pending
- [x] T2 — Diseñar y documentar las seis skills canónicas.
  - Spec: S1
  - Route:  .mentorkit/skills/
  - Commit: pending
- [x] T3 — Integrar discovery/routing y reglas de activación en ODD y AGENTS.
  - Spec: S3
  - Route: .mentorkit/odd/CONTRACT.md, AGENTS.md, skill adapters
  - Commit: pending
- [x] T4 — Distribuir skills mediante adaptadores nativos; los instaladores existentes ya copian los directorios nativos seleccionados y el núcleo ` .mentorkit/`.
  - Spec: S2,S4
  - Route: bootstrap.sh, bootstrap.ps1, installer/runtime skill directories
  - Commit: pending
- [x] T5 — Añadir pruebas de estructura, igualdad de mirrors y presencia por runtime en platform smoke; ejecución CI pendiente.
  - Spec: S1,S2,S3,S4
  - Route: tests/, .github/workflows/
  - Commit: pending
- [x] T6 — Actualizar README y documentación de ODD.
- [x] T7 — Definir el enrutamiento fase-aware y sincronizar las seis skills en todos los runtimes.
  - Spec: S3,S4,S5
  - Route:  .mentorkit/skills/REGISTRY.md, .mentorkit/odd/CONTRACT.md, .opencode/skills/odd-orchestrator/SKILL.md, AGENTS.md, README.md, runtime skill mirrors, tests/
  - Commit: pending
  - Spec: S4
  - Route: README.md
  - Commit: pending

## Verification

- [x] S1 — Seis skills canónicas con activation contract, hard rules, workflow y output contract.
- [x] S2 — Se verificaron los seis directorios por runtime y la identidad de sus árboles frente a las definiciones canónicas; smoke de instalación pendiente.
- [x] S3 — Contrato ODD y adaptadores indican que las skills son opcionales y subordinadas a autorización, scope y proporcionalidad.
- [x] S4 — README actualizado; se confirmó que bootstrap.sh y bootstrap.ps1 copian ` .mentorkit/` y los directorios nativos seleccionados.
- [x] S5 — Matriz fase→skill→condición/exclusión añadida al registry y reflejada en ODD, orchestrator, AGENTS y README; cada skill declara su fase primaria.
- [ ] Tests/checks: `python -I -m unittest discover -s tests -v` (pendiente de CI en Ubuntu, macOS y Windows).
- [ ] Regressions: pendientes de resultado de platform smoke.

## Log

L1. Integrar en MentorKit las skills de prioridad alta recomendadas tras analizar Gentleman-Programming/gentle-ai: cognitive-doc-design, work-unit-commits, chained-pr, skill-creator, skill-improver y skill-registry.

L2. Decisión de diseño: las skills serán capacidades de MentorKit, no una copia literal de reglas internas de Gentleman AI; ODD conserva autoridad y proporcionalidad.

L3. Se creó ` .mentorkit/skills/REGISTRY.md` y las seis definiciones canónicas bajo ` .mentorkit/skills/`.

L4. Se distribuyeron las seis skills a `.agents/skills/`, `.claude/skills/`, `.opencode/skills/`, `.cursor/skills/` y `.github/skills/`. Se compararon los SHA de los árboles por skill y todos coinciden con la fuente canónica.

L5. Se conectó el registro con `AGENTS.md`, `.mentorkit/odd/CONTRACT.md`, `.mentorkit/odd/README.md`, `odd-orchestrator` y los adaptadores nativos.

L6. Se añadió `tests/test_skill_registry.py` y se ampliaron los escenarios de instalación selectiva en `platform-smoke.yml`.

L7. README actualizado para documentar las seis capacidades y su distribución.

L8. PR #14 abierto contra `main`. Al comprobar el estado, GitHub aún no había asociado ejecuciones CI al commit de cabeza; la verificación de plataforma sigue pendiente.

L9. Se definió activación por fase para cada skill: auditoría durante EXPLORE; routing y decisión de PR chain / creación durante PLAN-ROUTE; documentación durante IMPLEMENT y VERIFY; commits después de verificar T# durante COMMIT.

L10. La matriz explícita y sus exclusiones se documentaron en ` .mentorkit/skills/REGISTRY.md`, `.mentorkit/odd/CONTRACT.md`, el orquestador OpenCode, `AGENTS.md` y README. Se añadieron pruebas para impedir que falte el contrato de activación o la matriz.

L11. Se sincronizaron los seis archivos canónicos con las distribuciones de cinco runtimes; validación automatizada pendiente de CI.

## Delivery

- Status: awaiting CI verification
- Branch: feat/high-priority-skills
- Review candidate: https://github.com/thewild001/MentorKit/pull/14
- Next step: obtener resultados de platform smoke, corregir cualquier regresión y solicitar merge solo después de verificar.
