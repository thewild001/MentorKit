---
name: work-unit-commits
description: Organiza commits atómicos y verificables para tareas ODD sustanciales, vinculando cada T# con evidencia y SHA. Actívala al cerrar unidades de trabajo, preparar handoffs o revisar trazabilidad Git.
---

# Work Unit Commits

## Activation contract
Usa esta capacidad para trabajo SUBSTANTIAL con tareas T# o cuando el usuario solicite commits revisables. No impongas commits por cada edición trivial ni crees commits si el usuario no ha autorizado esa acción en el contexto de entrega.

## Hard rules
- ODD sigue siendo la autoridad para autorización, alcance y clasificación.
- Un commit representa una unidad lógica revisable; no un archivo arbitrario ni una mezcla de tareas.
- Ejecuta las verificaciones aplicables antes de cerrar la unidad.
- Nunca registres un commit como válido si no existe o si no contiene el cambio esperado.
- No incluyas secretos, artefactos generados ni cambios ajenos al alcance.
- Push, PR y merge son decisiones independientes del commit.
- No reescribas historia compartida ni fuerces pushes sin autorización explícita.

## Workflow
1. Lee el documento `.mentorkit/.mentorkit/odd/tasks/<feature>.md` y selecciona el T# activo.
2. Comprueba `git status`, diff staged/unstaged y archivos afectados.
3. Confirma que el cambio implementa los S# referenciados y no incluye scope creep.
4. Ejecuta pruebas, lint, typecheck o build aplicables; conserva resultados.
5. Divide cambios mezclados antes de stagear. Revisa el diff staged completo.
6. Crea un commit con mensaje convencional, específico y descriptivo.
7. Obtén el SHA real y actualiza el T# con commit y evidencia.
8. Comprueba que el árbol queda en el estado esperado y que no se perdieron cambios.

## Commit message
Preferir: `<type>(<scope>): <imperative summary>`. El mensaje debe describir el resultado, no la conversación. Usa trailers o referencias a T# cuando el repositorio ya tenga esa convención; no inventes un estándar nuevo por esta skill.

## Output contract
Reporta T#, commit SHA, archivos incluidos, verificaciones ejecutadas y resultado. Si no fue posible verificar o crear el commit, deja el T# abierto y explica el bloqueo.

## ODD lifecycle activation

**Primary phase:** COMMIT, after the relevant T# implementation has passed its applicable VERIFY checks.

For SUBSTANTIAL work, activate when a T# is ready to close and its implementation, tests, and reviewable diff are stable. Run it once per completed logical work unit, not once per file or edit. The T# remains open if verification fails or the commit cannot be confirmed.

For SMALL work, do not invoke this skill by default; use it only when the user explicitly requests an atomic/reviewable commit or the repository's delivery policy requires one. This skill never authorizes push, PR creation, merge, or history rewriting.
