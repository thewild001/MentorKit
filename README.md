<div align="center">

# MentorKit

**Ingeniería de software agéntica, con el proceso justo para cada cambio.**

Workflow agnóstico del runtime, con adaptadores nativos para agentes de desarrollo y orientado a *Organic Driven Development* (ODD).

[![Platform Smoke Test](https://github.com/thewild001/MentorKit/actions/workflows/platform-smoke.yml/badge.svg?branch=main)](https://github.com/thewild001/MentorKit/actions/workflows/platform-smoke.yml)
![Linux · macOS · Windows](https://img.shields.io/badge/plataformas-Linux%20%C2%B7%20macOS%20%C2%B7%20Windows-0b1220?style=flat-square&labelColor=0b1220&color=38bdf8)
![OpenCode · Cursor · Codex · Claude Code · Pi · VS Code](https://img.shields.io/badge/agentes-OpenCode%20%C2%B7%20Cursor%20%C2%B7%20Codex%20%C2%B7%20Claude%20Code%20%C2%B7%20Pi%20%C2%B7%20VS%20Code-0b1220?style=flat-square&labelColor=0b1220&color=6366f1)

[Instalación](#instalación) &nbsp;·&nbsp; [ODD](#organic-driven-development-odd) &nbsp;·&nbsp; [Codebase](#comprensión-del-codebase) &nbsp;·&nbsp; [Agentes](#compatibilidad-con-agentes) &nbsp;·&nbsp; [Plataformas](#compatibilidad-multiplataforma) &nbsp;·&nbsp; [Contribuir](#contribuir)

</div>

---

MentorKit no impone una ceremonia uniforme. Decide cuánto proceso necesita cada trabajo: desde un cambio pequeño y localizado hasta una feature sustancial que requiere contexto persistente, planificación, tareas, verificación y unidades de entrega revisables.

| | |
|---|---|
| **Workflow** | ODD, con dos rutas: `SMALL` y `SUBSTANTIAL` |
| **Core** | ODD runtime-neutral + adaptadores nativos por agente; Python 3.12 (`uv`) para herramientas compartidas |
| **Agentes** | OpenCode · Cursor · Codex · Claude Code · Pi · VS Code Copilot, con un contrato común |
| **Conocimiento del codebase** | `codebase-memory-mcp` → Graphify → fingerprinting |
| **Inteligencia arquitectónica** | Archify 3.3.5, skill opcional y read-only para diagnóstico/diagramas; complementa Graphify y no se ejecuta por defecto |
| **Plataformas** | Linux · macOS · Windows (`amd64` y `arm64`) |

## Contenido

- [Instalación](#instalación)
- [Organic Driven Development (ODD)](#organic-driven-development-odd)
- [PRD opcional y planificación](#prd-opcional-y-planificación)
- [Comprensión del codebase](#comprensión-del-codebase)
- [Inteligencia arquitectónica](#inteligencia-arquitectónica)
- [Arquitectura](#arquitectura)
- [Sistema de capacidades](#sistema-de-capacidades)
- [Persistencia y continuidad](#persistencia-y-continuidad)
- [Compatibilidad con agentes](#compatibilidad-con-agentes)
- [Compatibilidad multiplataforma](#compatibilidad-multiplataforma)
- [Verificación y entrega](#verificación-y-entrega)
- [Desarrollo y validación local](#desarrollo-y-validación-local)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Estado y alcance](#estado-y-alcance)
- [Contribuir](#contribuir)

---

## Instalación

Ejecuta el instalador desde cualquier directorio. Por defecto, MentorKit se instala globalmente para el usuario; también puedes elegir instalarlo únicamente en el proyecto actual.

**Linux y macOS**

```bash
bash <(curl -fsSL "https://raw.githubusercontent.com/thewild001/MentorKit/main/bootstrap.sh")
```

**Windows (PowerShell)**

```powershell
irm "https://raw.githubusercontent.com/thewild001/MentorKit/main/bootstrap.ps1" -OutFile bootstrap.ps1
powershell -ExecutionPolicy Bypass -File .\bootstrap.ps1
```

> [!IMPORTANT]
> `MENTORKIT_BRANCH` es opcional y por defecto usa `main`. Solo debes definirla si quieres instalar otra rama o tag. Windows también puede usar Git Bash o WSL2 con el comando de Linux, pero no son requisitos.

### Selección de contexto

El instalador permite seleccionar uno o varios entornos: **Claude Code, OpenCode, Codex, Cursor, Pi y VS Code Copilot**. En terminal interactiva, navega con **↑ / ↓**, marca o desmarca con **Espacio** y confirma con **Enter**. Los contextos empiezan todos marcados; `A` selecciona todos, `N` limpia la selección y `Q` cancela. La interfaz es nativa y no requiere dependencias externas.

El asistente pregunta primero el alcance: **Global** (opción predeterminada, disponible en todos tus proyectos) o **Solo este proyecto**. La instalación global utiliza los directorios personales nativos de cada agente, actualiza los archivos administrados por MentorKit y conserva la configuración ajena; no escribe adaptadores en el proyecto actual. Respeta `CLAUDE_CONFIG_DIR`, `CODEX_HOME`, `PI_CODING_AGENT_DIR` y `XDG_CONFIG_HOME` cuando están definidos. La instalación local mantiene los artefactos dentro del repositorio.

También puedes automatizar o preseleccionar la instalación:

**Windows (PowerShell)**

```powershell
$env:MENTORKIT_CONTEXTS = "claude,codex,pi"
irm "https://raw.githubusercontent.com/thewild001/MentorKit/main/bootstrap.ps1" | iex
```

```bash
MENTORKIT_CONTEXTS=claude,codex,pi bash <(curl -fsSL "https://raw.githubusercontent.com/thewild001/MentorKit/main/bootstrap.sh")
```

Valores admitidos: `claude`, `opencode`, `codex`, `cursor`, `pi`, `vscode` o `all`. Si no hay terminal interactiva ni se define la variable, se instalan todos los contextos globalmente por defecto. Define `MENTORKIT_SCOPE=project` para automatizar una instalación local.

### Qué hace el instalador

| Paso | Acción |
|:---:|---|
| **1** | Descarga MentorKit, permite elegir el alcance y pregunta qué contextos instalar (o lee `MENTORKIT_SCOPE` y `MENTORKIT_CONTEXTS`). |
| **2** | Instala el núcleo compartido y el manifiesto en `~/.mentorkit/` (global) o `.mentorkit/` (proyecto). |
| **3** | Distribuye solo los adaptadores seleccionados en las rutas nativas personales o del proyecto de cada agente. |
| **4** | Si OpenCode está seleccionado, prepara Python 3.12, sus dependencias y los servidores MCP compatibles. |
| **5** | Muestra los contextos instalados y el alcance aplicado. |

#### Instalación limpia: runtime, no repositorio de desarrollo

La instalación utiliza una lista explícita de artefactos permitidos, compartida por Bash y PowerShell. Copia los contratos ODD, las plantillas, las skills, los agentes y el código requerido para ejecutar los componentes seleccionados. No despliega el entorno de desarrollo de MentorKit.

Quedan fuera del destino de instalación, entre otros:

- Tests, workflows de CI, `Makefile`, `.gitignore` y utilidades de mantenimiento.
- Tareas ODD históricas usadas para desarrollar MentorKit y el manual interno de pruebas de Security Gate.
- Scripts legacy de OpenSpec y fixtures de creación/validación de skills.
- `requirements.in`, que sirve para mantener dependencias durante el desarrollo; el runtime usa `requirements.lock`.

El directorio temporal utilizado para descargar y extraer el repositorio se elimina al terminar el bootstrap. En una instalación nueva, `.mentorkit/odd/tasks/` conserva únicamente su README inicial; las tareas del proyecto se crean a medida que ODD las necesita.

**Nota sobre MCP:** la configuración de codebase-memory para Pi y VS Code todavía no está implementada. El MCP de capacidades se integra únicamente con OpenCode y solo expone discovery, selección y resolución de solo lectura; no autoriza ni ejecuta capacidades. Si OpenCode no está seleccionado, el instalador no configura este servidor.

Para verificar una instalación local:

```bash
bash .opencode/mentorkit-verify.sh
```

```powershell
powershell -ExecutionPolicy Bypass -File .\.opencode\mentorkit-verify.ps1
```

Para verificar el runtime de OpenCode instalado globalmente en Linux/macOS:

```bash
export MENTORKIT_RUNTIME_DIR="$HOME/.mentorkit"
export MENTORKIT_OPENCODE_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/opencode"
uv run --python 3.12 "$MENTORKIT_OPENCODE_DIR/mentorkit.py" verify
```

En Windows PowerShell:

```powershell
$env:MENTORKIT_RUNTIME_DIR = Join-Path $HOME ".mentorkit"
$configHome = if ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } else { Join-Path $HOME ".config" }
$env:MENTORKIT_OPENCODE_DIR = Join-Path $configHome "opencode"
uv run --python 3.12 (Join-Path $env:MENTORKIT_OPENCODE_DIR "mentorkit.py") verify
```

### Variables de entorno

| Variable | Efecto |
|---|---|
| `MENTORKIT_BRANCH` | Rama o tag a instalar (por defecto `main`). |
| `MENTORKIT_SCOPE` | Alcance: `global` (predeterminado) o `project`. |
| `MENTORKIT_CONTEXTS` | Contextos separados por comas; admite `claude,opencode,codex,cursor,pi,vscode` o `all`. |
| `MENTORKIT_MCP_CLIENTS` | Agentes a configurar, separados por comas: `claude,codex,opencode,cursor` (por defecto, los cuatro). |
| `MENTORKIT_SKIP_MCP=1` | Omite la instalación y la verificación de `codebase-memory-mcp`. |
| `MENTORKIT_CBM_DIR` | Directorio del binario del MCP (por defecto `~/.local/bin`, o `%LOCALAPPDATA%\Programs\codebase-memory-mcp` en Windows). |
| `UV_LINK_MODE` | Modo de instalación de archivos de `uv`; MentorKit usa `copy` por defecto para evitar advertencias cuando caché y entorno virtual están en sistemas de archivos distintos. Un valor definido por el usuario tiene prioridad. |

<details>
<summary><strong>Solución de problemas</strong></summary>

<br>

| Síntoma | Causa y solución |
|---|---|
| `404` al descargar, o `@ <rama>` con el nombre mal escrito | `MENTORKIT_BRANCH` viene de tu entorno con un valor incorrecto. Ejecuta `unset MENTORKIT_BRANCH` (PowerShell: `Remove-Item Env:MENTORKIT_BRANCH`) y vuelve a lanzar el comando. |
| `El release de '<rama>' es anterior a este bootstrap` | Esa rama no incluye `.opencode/mentorkit.py`. Indica una rama con la migración ODD en `MENTORKIT_BRANCH`. |
| `SHA-256 no coincide` | El binario descargado no es el esperado y no se instala nada. Reintenta y, si persiste, revisa proxies o cachés que alteren la descarga. |
| Un agente aparece como `x` en la verificación | Su archivo de configuración no es JSON/TOML válido (no se sobrescribe) o apunta a un binario inexistente. Corrígelo y ejecuta `uv run --python 3.12 .opencode/mentorkit.py configure-mcp`. |

</details>

## Organic Driven Development (ODD)

ODD es el modelo de orquestación de MentorKit. El proceso se adapta a la complejidad y al riesgo, no al revés.

```text
User Request
     ↓
Authorization
     ↓
Explore / Understand
     ↓
Resolve material uncertainty
     ↓
Classify
  ┌──┴───────────┐
 SMALL        SUBSTANTIAL
   │                │
   ▼                ▼
Implement       Durable ODD Task
   │.mentorkit/odd/tasks/<feature>.md
   │                │
   │           Plan / Route as needed
   │                │
   └───────┬────────┘
           ▼
        Verify
           ▼
   Commit / Review as authorized
           ▼
         Close
```

| Ruta | Cuándo | Qué implica |
|---|---|---|
| **SMALL** | Cambio localizado, de bajo riesgo y suficientemente comprendido. | Se implementa y verifica siguiendo los patrones existentes, sin documentación persistente por mera formalidad. |
| **SUBSTANTIAL** | Feature, migración, cambio arquitectónico, refactor transversal, lógica no trivial o trabajo que abarca varias unidades, decisiones relevantes o sesiones. | Antes de tocar código se crea `.mentorkit/odd/tasks/<feature-name>.md`, con el objetivo, las especificaciones verificables (`S#`), las tareas (`T#`), la verificación, el registro de avance y el estado de entrega. |

### Autorización y control de alcance

- Pedir un análisis o una explicación no autoriza cambios de código.
- Un hallazgo no equivale a autorización, y los cambios de alcance la requieren.
- Generar un plan no autoriza implementarlo.
- Push, pull request, merge y despliegue son decisiones de entrega independientes.

---

## PRD opcional y planificación

**Un PRD no es un requisito para usar ODD.** Una solicitud directa es una entrada de primera clase, y la existencia de un PRD no determina si el cambio es `SMALL` o `SUBSTANTIAL`.

<table>
<tr>
<td width="50%" valign="top">

**Sin PRD**

```text
User Request
     ↓
Authorization + Exploration
     ↓
Codebase Knowledge
     ↓
Plan / Route when justified
     ↓
ODD Feature Document
(si es SUBSTANTIAL)
     ↓
S# / T# → Implementation
```

</td>
<td width="50%" valign="top">

**Con PRD**

```text
User Request + optional PRD
             ↓
       document-extractor
             ↓
       Normalized PRD
             ↓
          prd-reader
             ↓
         PRD Analysis
             ↓
 Codebase Knowledge + Policies
             ↓
     Implementation Plan
             ↓
 ODD S# / T# → Implementation
```

</td>
</tr>
</table>

El PRD aporta requisitos estructurados cuando existe; no sustituye la exploración del repositorio. El plan se genera cuando la complejidad o la solicitud lo justifican, no porque se haya adjuntado un documento.

**Formatos documentales.** `document-extractor` normaliza el contenido y `prd-reader` analiza los requisitos, de modo que la planificación no depende del formato:

| Formato | Notas |
|---|---|
| PDF digital | Extracción directa. |
| PDF escaneado | Puede requerir OCR. El contenido no extraído no se inventa. |
| DOCX · ODT | Extracción directa. |
| DOC | Mediante el backend `anydoc`. |

**Artefactos.** El *Implementation Plan* describe la ruta técnica y arquitectónica; el *ODD Feature Document* es la fuente de verdad del estado de ejecución. Un plan puede existir sin autorización para implementar.

```text
.mentorkit/odd/
├── CONTRACT.md
├── planning/
│   ├── CONTRACT.md
│   ├── README.md
│   ├── templates/implementation-plan.md
│   └── <feature-name>.md       # si el plan es material o solicitado
└── tasks/
    └── <feature-name>.md       # trabajo SUBSTANTIAL
```

---

## Comprensión del codebase

Entender el repositorio es una capacidad central de MentorKit, y ningún PRD puede reemplazarla. El contrato de conocimiento define este orden de preferencia:

```text
codebase-memory-mcp
        ↓ si no está disponible o no basta
Graphify
        ↓ si no está disponible o no basta
Fingerprinting + inspección directa
```

**Qué se analiza:** arquitectura y límites entre módulos · puntos de entrada y dependencias · patrones y *golden examples* · módulos críticos y *blast radius* · pruebas y mecanismos de verificación · configuración, CI/CD y restricciones de ejecución · políticas y decisiones arquitectónicas.

El proveedor de conocimiento acelera la exploración, pero **el repositorio observado sigue siendo la fuente de verdad**. Si el grafo está obsoleto o contradice el código, MentorKit valida el estado real y actualiza o descarta la inferencia.

| Nivel de evidencia | Significado |
|---|---|
| **Observed** | Evidencia directa en el repositorio o en la solicitud del usuario. |
| **Inferred** | Conclusión deducida a partir de evidencias. |
| **Proposed** | Solución o decisión sugerida por MentorKit. |
| **Confirmed** | Decisión aceptada explícitamente como política o requisito del proyecto. |

Una inferencia nunca se convierte en silencio en una política obligatoria. Contrato: [`.mentorkit/odd/knowledge/CONTRACT.md`](.mentorkit/odd/knowledge/CONTRACT.md).

### codebase-memory-mcp

El instalador deja el MCP listo sin pasos manuales.

| Aspecto | Comportamiento |
|---|---|
| **Versión** | Fijada en `v0.11.0`, con el SHA-256 de cada plataforma embebido en `.opencode/mentorkit.py`. Si el hash no coincide, no se instala nada. |
| **Binario** | Linux usa el build estático `portable`. Compatible con `amd64` y `arm64` en Linux, macOS y Windows. |
| **Configuración** | Solo se escribe la entrada MCP y se conserva el resto del archivo. La primera vez se guarda una copia `.mentorkit.bak`. |
| **Verificación** | `mentorkit-verify` abre una sesión MCP real (`initialize` + `tools/list`) y comprueba que cada agente apunta a un binario existente. |
| **Seguridad** | Un archivo con JSON o TOML inválido nunca se sobrescribe, y el instalador termina con error. |

| Agente | Archivo de configuración |
|---|---|
| Claude Code | `~/.claude.json` (`mcpServers`; respeta `CLAUDE_CONFIG_DIR`) |
| Codex | `~/.codex/config.toml` (`[mcp_servers.codebase-memory-mcp]`; respeta `CODEX_HOME`) |
| OpenCode | `~/.config/opencode/opencode.json` (`mcp`; respeta `XDG_CONFIG_HOME`) |
| Cursor | `~/.cursor/mcp.json` (`mcpServers`) |

Para actualizar la versión, cambia `CBM_VERSION` y los hashes de `CBM_ASSETS` en `mentorkit.py`.

---

## Inteligencia arquitectónica

MentorKit incorpora una skill opcional de Archify para diagnóstico arquitectónico y diagramas trazables. Se activa solo cuando ODD determina que ciclos, acoplamiento, hotspots o una vista de arquitectura aportan evidencia que no cubre suficientemente la exploración habitual o Graphify. No forma parte de la instalación ni del flujo obligatorio; requiere una instalación local verificada de Archify 3.3.5 y Node.js 18 o superior. La skill opera en modo read-only y no publica ni adjunta artefactos.

La definición canónica y sus límites están en [`.mentorkit/skills/archify/SKILL.md`](.mentorkit/skills/archify/SKILL.md); el enrutamiento se mantiene en [`.mentorkit/skills/REGISTRY.md`](.mentorkit/skills/REGISTRY.md).

## Arquitectura

```text
MentorKit
├── ODD Engine
│   ├── Authorize
│   ├── Explore
│   ├── Uncertainty
│   ├── Classify
│   ├── Track
│   ├── Plan / Route
│   ├── Implement
│   ├── Verify
│   └── Close
├── Engineering Capabilities
│   ├── Codebase Graph / Knowledge
│   ├── Fingerprinting
│   ├── Optional PRD Analysis
│   ├── Spec Writer
│   ├── TDD / Debugging
│   ├── Parallel Agents
│   ├── Code Review
│   └── Git
├── Durable Project Context
│   ├── Constitution / Policies
│   ├── Architecture / Patterns
│   ├── Implementation Plans
│   └── ODD Feature Documents
└── Runtime Adapters
    ├── OpenCode (MCP de capacidades read-only)
    ├── Cursor
    ├── Codex
    ├── Claude Code
    ├── Pi
    └── VS Code Copilot
```

La metodología ODD tiene un contrato común. Los archivos de cada agente son adaptadores nativos, no implementaciones independientes.

### Integración reciente: Capability System y Security Gate

La integración se incorporó a `main` mediante el [PR #16](https://github.com/thewild001/MentorKit/pull/16), que consolidó 220 commits y 48 archivos de la evolución del sistema de capacidades y su flujo de aprobación.

**Cambios incorporados:**
- Sistema de capacidades con contratos, discovery, selección determinista, resolución de dependencias, validación de inputs y entrypoints confiables.
- Puente MCP local para OpenCode con operaciones exclusivamente read-only: `capabilities_discover`, `capabilities_select` y `capabilities_resolve`.
- Broker foreground de aprobación humana, con re-resolución del plan contra el catálogo actual y autorización ligada al contenido y alcance exactos.
- Grants HMAC efímeros, claims SQLite de un solo uso y evidencia ODD con cadena de hashes para detectar alteraciones.
- CLI **MENTORKIT · SECURITY GATE**, con interfaz premium basada en Rich opcional y fallback estándar.
- Integración broker → `CapabilityExecutor` limitada al `RecordingExecutionAdapter`; no habilita efectos externos ni adaptadores reales.
- Pruebas multiplataforma e integración de la CLI para aprobación, denegación y expiración.

**Verificación y límites:** GitHub Actions run [#460](https://github.com/thewild001/MentorKit/actions/runs/47001576500) pasó sus 10 jobs. Ubuntu, macOS y Windows ejecutaron 179 tests cada uno, con un skip esperado por ausencia de un PRD de muestra. La tarea ODD T5c continúa abierta hasta completar el procedimiento manual desde una terminal real e independiente. El broker no proporciona garantías de exactly-once ni protege frente a procesos maliciosos que operen con la misma cuenta del sistema operativo.

### Sistema de capacidades

El sistema de capacidades define cómo MentorKit descubre, selecciona, resuelve y autoriza capacidades reutilizables de forma agnóstica al runtime. Es una capa subordinada a ODD, no un segundo orquestador.

MentorKit diferencia tres clases de artefactos: **runtime capabilities**, implementadas como paquete Python en `.mentorkit/capabilities/runtime/capabilities/` (con contratos, documentación y threat model en el directorio `runtime/`); **capability descriptors**, declarados por proyecto en `.mentorkit/capabilities/catalog/`; y **agent skills**, instrucciones reutilizables en `.mentorkit/skills/`. Las skills no se importan automáticamente al catálogo y los descriptores no contienen código ejecutable ni autorizan por sí solos una operación. Consulta [la estructura canónica](.mentorkit/README.md).

**Estado actual:**
- Fases 1–6: contratos, discovery, selección, resolución, primitivas host-side de ejecución, lifecycle, evidencia y ranking determinista.
- Fase 7: servidor MCP local de OpenCode con discovery, selección y resolución exclusivamente read-only.
- Fase 8: broker host-side CLI de primer plano, re-resolución desde el catálogo actual, aprobación humana interactiva, registro de eventos ODD en SQLite, grants HMAC efímeros y verificación durable contra replay.
- Fase 9: integración host-side broker → `CapabilityExecutor`, restringida al `RecordingExecutionAdapter`, con consumo durable one-shot antes de registrar la invocación; sin efectos externos.
- Pendiente: validación manual del flujo interactivo en una terminal real. Los adaptadores reales y los efectos externos permanecen fuera del alcance de esta fase.

Principio central: descubrir no significa seleccionar; seleccionar no autoriza; autorizar no ejecuta automáticamente.

Consulta el [Contrato del sistema de capacidades](.mentorkit/capabilities/runtime/CONTRACT.md), la [guía de uso](.mentorkit/capabilities/runtime/README.md), el [threat model de autorización](.mentorkit/capabilities/runtime/AUTHORIZATION-THREAT-MODEL.md) y el [procedimiento de validación manual del Security Gate](.mentorkit/capabilities/runtime/SECURITY_GATE_MANUAL_TEST.md). El broker se inicia manualmente desde una terminal independiente mediante `PYTHONPATH=.mentorkit/capabilities/runtime python -m capabilities.approve`; requiere un catálogo completo, un ODD task existente y un registro de entrypoints host-owned fuera del workspace. La CLI registra la decisión, pero no ejecuta la capacidad. Su grant HMAC vive solo en memoria y desaparece al cerrar el proceso. Existe además un método host-side `approve_and_record()` para verificar el handoff al executor usando exclusivamente el adaptador `recording`, que registra nombres de entrypoints/campos sin realizar efectos; no se expone en la CLI ni en MCP. La interfaz se presenta como **MENTORKIT · SECURITY GATE**: usa Rich opcional para una revisión visual premium en terminal y conserva un fallback estándar sin dependencias; la presentación no altera el protocolo de autorización. La suite automatizada pasó en Ubuntu, macOS y Windows con **179 tests por plataforma y un único skip esperado** (`test_sample`, porque no se suministró un PRD de muestra). Las pruebas de integración atraviesan la CLI real mediante streams TTY-like y cubren aprobación, denegación y expiración. La validación operativa por una persona en una terminal real e independiente sigue pendiente (T5c); consulta el [procedimiento manual](.mentorkit/capabilities/runtime/SECURITY_GATE_MANUAL_TEST.md). El MCP no expone herramientas `authorize` ni `execute`; tampoco recibe las claves, el registro de aprobación ni el estado de replay por su protocolo. Esta separación no pretende aislar procesos que operan bajo la misma cuenta del sistema operativo.

Las primitivas HMAC, los claims SQLite y el ledger de aprobación no ofrecen garantías de exactly-once, rollback ni protección contra malware o procesos comprometidos del mismo usuario. El ledger usa una cadena de hashes para detectar corrupción o modificaciones parciales, no para resistir la reescritura completa por un atacante con acceso al mismo archivo. Los reintentos siguen desactivados por defecto y requieren idempotencia declarada y soporte del adaptador. Las salidas declaradas se validan estrictamente. El puente MCP lee únicamente descriptores JSON explícitos en `.mentorkit/capabilities/catalog/`; no explora el catálogo de skills ni directorios de agentes. El paquete difiere la carga de los módulos host-side de ejecución, lifecycle y evidencia al importar el runtime read-only.

---

## Persistencia y continuidad

El trabajo sustancial se persiste en un documento local y versionable: `.mentorkit/odd/tasks/<feature-name>.md`.

| Mecanismo | Rol |
|---|---|
| **LocalFile** | Obligatorio para el estado durable de trabajo `SUBSTANTIAL`. |
| **Engram** | Backend de memoria opcional, cuando esté disponible. |
| **Todo lists y scratchpads** | Estado de ejecución temporal. No reemplazan el documento ODD. |

Al reanudar, MentorKit lee el documento ODD, inspecciona el estado real del repositorio y el diff, y reconcilia cualquier memoria externa con lo observado. La memoria no autoriza cambios ni prevalece sobre el repositorio. Detalles: [`.mentorkit/odd/PERSISTENCE.md`](.mentorkit/odd/PERSISTENCE.md).

---

## Compatibilidad con agentes

| Agente | Integración |
|---|---|
| **OpenCode** | `.opencode/skills/`, `.opencode/agents/`, `AGENTS.md`, MCP local de capacidades (discovery/selection/resolution) |
| **Cursor** | `.cursor/rules/`, `AGENTS.md` |
| **Codex** | `AGENTS.md`, `.agents/skills/` |
| **Claude Code** | `CLAUDE.md`, `.claude/skills/` |
| **Pi** | `AGENTS.md`, `.agents/skills/` (Agent Skills nativo); MCP específico pendiente |
| **VS Code Copilot** | `.github/copilot-instructions.md`, `.github/agents/`, `.github/skills/`; MCP específico pendiente |

`AGENTS.md` y los contratos bajo `.mentorkit/odd/` describen la semántica compartida y cada runtime la adapta a sus convenciones. La profundidad de integración puede variar según las capacidades de cada agente, en especial en proveedores MCP y conocimiento del codebase.

---

## Compatibilidad multiplataforma

| Sistema | Instalación y verificación |
|---|---|
| **Linux** | Scripts POSIX |
| **macOS** | Scripts POSIX |
| **Windows** | PowerShell nativo (`bootstrap.ps1`, `install-mentorkit.ps1`), además de Git Bash y WSL2 |

El runtime de herramientas compartidas es `.opencode/mentorkit.py`, ejecutado por `uv` con Python 3.12. Pi y VS Code consumen el contrato y las skills mediante sus mecanismos nativos; no requieren ejecutar ese runtime para aplicar ODD.

### Integración continua

El workflow [`platform-smoke.yml`](.github/workflows/platform-smoke.yml) se ejecuta en Ubuntu, macOS y Windows con cada push a esta rama y con cada pull request hacia ella o hacia `main`. Instala **la rama bajo prueba**, no la base del PR, y comprueba:

- el bootstrap en un proyecto limpio;
- el runtime nativo y sus dependencias (`mentorkit-verify`);
- la instalación del MCP, el handshake real y la configuración de Claude, Codex, OpenCode y Cursor (Pi y VS Code utilizan adaptadores nativos de instrucciones/skills; MCP específico pendiente de validar);
- la creación de documentos ODD (`odd-task`);
- los contratos de planificación, PRD multiformato, conocimiento del codebase y compatibilidad entre agentes.

Pendiente de validar a mano: Windows PowerShell 5.1 (CI usa PowerShell 7), una sesión funcional real de OpenCode con el servidor MCP de capacidades y los escenarios de [Desarrollo y validación local](#desarrollo-y-validación-local).

---

## Verificación y entrega

Cuando hay un resultado determinista, se prefiere el ciclo `RED → GREEN → REFACTOR`. La verificación se ajusta al riesgo y a las prácticas reales del repositorio: pruebas, lint, typecheck, build, análisis estático y comprobaciones funcionales.

Para una unidad sustancial, el flujo habitual es:

1. Implementar el `T#` autorizado.
2. Ejecutar las verificaciones aplicables.
3. Registrar la evidencia y actualizar el documento ODD.
4. Crear un commit atómico y revisable cuando corresponda.
5. Registrar el SHA del commit en el `T#`.

Nunca se declara completado un trabajo sin evidencia de verificación. Un commit no implica permiso para hacer push, abrir un PR, fusionar o desplegar.

---

## Desarrollo y validación local

```bash
git clone --branch main https://github.com/thewild001/MentorKit.git
cd MentorKit
make install
make verify
make odd-check
```

Consulta `make help` para ver los targets disponibles.

<details>
<summary><strong>Escenarios de validación</strong></summary>

<br>

- Cambio `SMALL` sin PRD.
- Cambio `SUBSTANTIAL` sin PRD.
- Planificación a partir de un PRD.
- PRD en PDF, DOCX, DOC y ODT.
- Cambios que cruzan varios módulos.
- Interrupción y reanudación.
- Hallazgos fuera del alcance autorizado.
- Proveedor MCP ausente o desactualizado.
- Instalación y verificación en Linux, macOS y Windows.
- Comportamiento de los adaptadores de cada agente disponible.

</details>

---

## Estructura del repositorio

```text
MentorKit/
├── .mentorkit/
│   ├── README.md
│   ├── odd/
│   │   ├── CONTRACT.md
│   │   ├── knowledge/
│   │   ├── planning/
│   │   └── tasks/
│   ├── capabilities/
│   │   ├── catalog/              # descriptores JSON declarativos
│   │   └── runtime/
│   │       ├── capabilities/     # paquete Python importable del motor
│   │       ├── CONTRACT.md
│   │       ├── README.md
│   │       ├── AUTHORIZATION-THREAT-MODEL.md
│   │       ├── SECURITY_GATE_MANUAL_TEST.md
│   │       └── requirements-ui.txt
│   ├── skills/                   # catálogo canónico de skills
│   ├── constitution.template.md
│   └── install.json             # generado por el instalador
├── .opencode/
│   ├── agents/
│   ├── skills/
│   ├── capabilities_mcp.py
│   ├── mentorkit.py
│   └── requirements.lock
├── .github/workflows/
├── .agents/ · .claude/ · .cursor/ · .pi/
├── AGENTS.md
├── CLAUDE.md
├── bootstrap.sh
├── bootstrap.ps1
└── Makefile
```

OpenSpec se conserva solo por compatibilidad durante la migración. El objetivo es retirarlo del flujo central una vez validados los casos reales.

---

## Estado y alcance

Esta versión integra ODD y los seis adaptadores de agente: Claude Code, OpenCode, Codex, Cursor, Pi y VS Code Copilot.

| Objetivo | Estado |
|---|---|
| ODD como capa central de orquestación | Implementado |
| PRD y planificación como capacidades opcionales | Implementado |
| Comprensión del codebase con `codebase-memory-mcp` | Implementado para Claude, Codex, OpenCode y Cursor; configuración Pi/VS Code pendiente |
| Contrato runtime-neutral del sistema de capacidades | Definido |
| Puente MCP de capacidades para OpenCode | Implementado para discovery/selection/resolution; solo lectura |
| Discovery y selección determinista | Implementados |
| Resolución de dependencias, inputs y entrypoints confiables | Implementada; primitivas HMAC y executor core disponibles para host confiable; ejecución desde runtimes pendiente |
| Replay durable de autorizaciones | Integrado con broker y executor mediante claims SQLite de un solo uso; suite multiplataforma aprobada |
| Persistencia durable y recuperación entre sesiones | Implementado |
| Contrato común y adaptadores existentes para OpenCode, Cursor, Codex y Claude Code | Implementado |
| Adaptadores nativos Pi y VS Code Copilot | Implementados; validación funcional en entornos reales pendiente |
| Retirada progresiva de OpenSpec | Pendiente de validar |
| Validación funcional con casos reales | Pendiente |

El proyecto contiene la integración de ODD y los adaptadores para los seis agentes. Las capacidades pendientes de validación se identifican explícitamente en la tabla anterior; consulta las verificaciones disponibles y evalúa los requisitos de tu entorno antes de incorporarlo a tus flujos de trabajo.

---

## Skills especializadas

MentorKit incorpora un catálogo de capacidades operativas especializadas, activadas según la necesidad de cada tarea y siempre subordinadas al contrato ODD.

| Skill | Propósito |
|---|---|
| `cognitive-doc-design` | Diseñar y revisar documentación técnica orientada a comprensión y tareas |
| `work-unit-commits` | Crear commits atómicos y verificables vinculados a tareas `T#` |
| `chained-pr` | Planificar PRs dependientes cuando un cambio no se pueda revisar bien como una sola unidad |
| `skill-creator` | Crear nuevas skills con activación, reglas y salidas verificables |
| `skill-improver` | Auditar y mejorar skills existentes |
| `skill-registry` | Descubrir, seleccionar y enrutar capacidades |

El registro canónico está en [`.mentorkit/skills/REGISTRY.md`](.mentorkit/skills/REGISTRY.md), y las definiciones fuente en `.mentorkit/skills/<name>/SKILL.md`. Los instaladores distribuyen adaptadores nativos para Codex/Pi (`.agents/skills/`), Claude Code (`.claude/skills/`), OpenCode (`.opencode/skills/`), Cursor (`.cursor/skills/`) y VS Code Copilot (`.github/skills/`).

Las copias de runtime deben permanecer idénticas a su definición canónica. Para mantenerlas, modifica primero `.mentorkit/skills/` y sincroniza las rutas nativas.

### Cuándo se activa cada skill

| Momento del flujo ODD | Skill | Condición |
|---|---|---|
| EXPLORE / UNCERTAINTY | `skill-improver` | Auditoría solicitada de skills; por defecto solo lectura |
| PLAN / ROUTE | `skill-registry` | Búsqueda ligera cuando una capacidad especializada pueda aportar valor; carga completa solo ante ambigüedad o mantenimiento |
| PLAN / ROUTE | `chained-pr` | Cambio SUBSTANTIAL con slices dependientes y revisables por separado |
| PLAN / ROUTE → IMPLEMENT | `skill-creator` | Existe una necesidad reutilizable y el usuario autorizó crear la skill |
| IMPLEMENT → VERIFY / REVIEW | `cognitive-doc-design` | Se crea o reestructura documentación técnica dentro del alcance |
| VERIFY → COMMIT | `work-unit-commits` | Cada T# SUBSTANTIAL superado por sus verificaciones está listo para commit |

La matriz completa, incluidas las exclusiones y los criterios de enrutamiento, está en [`.mentorkit/skills/REGISTRY.md`](.mentorkit/skills/REGISTRY.md).

**Principio de activación:** ODD decide si una capacidad es necesaria; la skill determina cómo ejecutarla cuando llega su momento. Por tanto:

- Las seis skills no se cargan ni ejecutan en bloque al comenzar una tarea.
- La matriz es condicional, no una secuencia ni un checklist obligatorio. Se activa únicamente la capacidad que aporte valor en la fase correspondiente.
- Consultar `skill-registry` puede limitarse a una búsqueda en el índice; no obliga a cargar sus instrucciones completas.
- `skill-improver` trabaja en modo de solo lectura por defecto; las modificaciones requieren autorización.
- `skill-creator` solo crea una capacidad reutilizable cuando la necesidad está confirmada y el usuario ha autorizado su creación.
- `work-unit-commits` actúa después de verificar una unidad sustancial; no autoriza por sí misma push, PR, merge ni reescritura del historial.
- Una skill no amplía el alcance autorizado ni sustituye las decisiones de ODD sobre clasificación, planificación, verificación y cierre.
- Si un runtime no dispone de una skill, se considera no disponible en ese entorno; no se debe asumir que otro adaptador la ha cargado.

En consecuencia, los cambios `SMALL` normalmente no activan ninguna de estas skills. Para trabajo `SUBSTANTIAL`, se seleccionan solo cuando sus condiciones se cumplen.

## Contribuir

1. Comprende el contexto del repositorio antes de modificarlo.
2. Mantén los cambios dentro del alcance autorizado.
3. Adapta el proceso a la complejidad real del cambio.
4. Actualiza los artefactos ODD en trabajo sustancial.
5. Ejecuta las verificaciones aplicables y documenta su evidencia.
6. Usa commits atómicos y descriptivos.
7. Abre un PR cuando corresponda.

---

<div align="center">

Desarrollado por [thewild001](https://github.com/thewild001) · [github.com/thewild001/MentorKit](https://github.com/thewild001/MentorKit)

</div>

