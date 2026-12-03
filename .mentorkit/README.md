# .mentorkit — núcleo compartido

Este directorio contiene los artefactos y dependencias propios de MentorKit que se instalan en el proyecto consumidor.

## Estructura

- `odd/`: contratos runtime-neutral, tareas, planificación, conocimiento y persistencia ODD.
- `capabilities/`: sistema de capacidades, resolución, autorización, broker, executor y Security Gate.
- `skills/`: registro y definiciones canónicas de skills especializadas.
- `catalog/capabilities/`: descriptores de capacidades del proyecto consumidor. Es un catálogo explícito y opt-in; no contiene código del runtime.
- `runtime/`: entorno virtual Python, archivos de dependencias bloqueadas y estado auxiliar del runtime compartido.
- `install.json`: manifiesto generado por el instalador con los contextos seleccionados y la versión/rama instalada.

## Límites

Los adaptadores y entrypoints de los agentes permanecen en sus ubicaciones nativas de la raíz del proyecto (por ejemplo, `.opencode/`, `.cursor/`, `.claude/`, `.agents/`, `.github/`, `.pi/`, `AGENTS.md` y `CLAUDE.md`). Estos adaptadores apuntan al núcleo de este directorio; no duplican su semántica.

No colocar secretos, credenciales ni registros de autorización en este directorio. El estado sensible del broker se almacena fuera del workspace, bajo el directorio de estado del usuario.
