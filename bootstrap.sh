#!/usr/bin/env bash
# =============================================================================
# MentorKit — One-liner bootstrap
#
# Uso:
#   bash <(curl -fsSL "https://raw.githubusercontent.com/thewild001/MentorKit/main/bootstrap.sh")
#
# Probar una rama:
#   MENTORKIT_BRANCH=feature/odd-migration \
#   bash <(curl -fsSL "https://raw.githubusercontent.com/thewild001/MentorKit/feature/odd-migration/bootstrap.sh")
#
# El bootstrap solo descarga el release del repo, copia los artefactos y delega
# la preparación del runtime al instalador local. No contiene credenciales.
# =============================================================================

set -euo pipefail

REPO="thewild001/MentorKit"
BRANCH="${MENTORKIT_BRANCH:-main}"
GITHUB_CODELOAD_HOST="https://codeload.github.com"

CYAN='\033[0;36m'; DIM='\033[2m'; GREEN='\033[0;32m'; RED='\033[0;31m'; RESET='\033[0m'
[[ ! -t 1 ]] && CYAN='' DIM='' GREEN='' RED='' RESET=''

fail() {
    echo -e "  ${RED}x${RESET} $*" >&2
    exit 1
}

echo -e "\n  ${CYAN}MentorKit${RESET}  ${DIM}ODD — One-liner installer${RESET}"
echo -e "  ${DIM}GitHub: ${REPO} @ ${BRANCH}${RESET}\n"

# ---------------------------------------------------------------------------
# Preconditions
# ---------------------------------------------------------------------------

command -v curl >/dev/null 2>&1 || fail "Se requiere curl."
command -v tar  >/dev/null 2>&1 || fail "Se requiere tar."
command -v bash >/dev/null 2>&1 || fail "Se requiere bash."

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

if [[ -n "${MENTORKIT_COMMIT:-}" ]]; then
    TARBALL_URL="${GITHUB_CODELOAD_HOST}/${REPO}/tar.gz/${MENTORKIT_COMMIT}"
else
    TARBALL_URL="${GITHUB_CODELOAD_HOST}/${REPO}/tar.gz/refs/heads/${BRANCH}"
fi
ARCHIVE="${TMP}/mentorkit.tar.gz"

# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------

echo -e "  ${DIM}1/3${RESET}  Descargando release..."
if ! curl -fsSL --retry 3 --retry-delay 2 --max-time 180 "$TARBALL_URL" -o "$ARCHIVE"; then
    hint=""
    if [[ -n "${MENTORKIT_BRANCH:-}" ]]; then
        hint="
            MENTORKIT_BRANCH='${MENTORKIT_BRANCH}' viene de tu entorno. Si es un error de escritura:
              unset MENTORKIT_BRANCH"
    fi
    fail "No se pudo descargar MentorKit desde GitHub.
            Repositorio: ${REPO}
            Rama:        ${BRANCH}
            URL:         ${TARBALL_URL}
            Comprueba que la rama existe y que el repositorio es accesible.${hint}"
fi

[[ -s "$ARCHIVE" ]] || fail "GitHub devolvió un archivo vacío."

# ---------------------------------------------------------------------------
# Extract
# ---------------------------------------------------------------------------

echo -e "  ${DIM}2/3${RESET}  Extrayendo..."
tar -xzf "$ARCHIVE" -C "$TMP" || fail "No se pudo extraer el tarball."

REPO_DIR=""
while IFS= read -r d; do
    if [[ -d "$d/.opencode" && -f "$d/.opencode/install-mentorkit.sh" ]]; then
        REPO_DIR="$d"
        break
    fi
done < <(find "$TMP" -mindepth 1 -maxdepth 1 -type d -print)

[[ -n "$REPO_DIR" ]] || fail "El release no contiene un instalador MentorKit válido."

# This bootstrap delegates to .opencode/mentorkit.py. Releases from before the ODD
# migration (e.g. `main` until it is merged) ship a self-contained installer that
# prints its own banner and does not follow this flow. Stop here instead of
# running a mismatched pair, which is what produced a second, older splash.
if [[ ! -f "$REPO_DIR/.opencode/mentorkit.py" ]]; then
    fail "El release de '${BRANCH}' es anterior a este bootstrap (no incluye .opencode/mentorkit.py).
     Indica la rama que corresponde a este bootstrap con MENTORKIT_BRANCH:
       MENTORKIT_BRANCH=<rama> bash <(curl -fsSL \"https://raw.githubusercontent.com/${REPO}/<rama>/bootstrap.sh\")"
fi

# ---------------------------------------------------------------------------
# Context selector presentation
# ---------------------------------------------------------------------------
render_context_menu() {
    local i icon label detail accent="" muted="" reset="" bold="" charmap=""
    local vline='│' top='┌────────────────────────────────────────────────────────────┐'
    local middle='├────────────────────────────────────────────────────────────┤'
    local bottom='└────────────────────────────────────────────────────────────┘'
    charmap="$(locale charmap 2>/dev/null || true)"
    if [[ "$charmap" != "UTF-8" ]]; then
        vline='|'
        top='+------------------------------------------------------------+'
        middle='+------------------------------------------------------------+'
        bottom='+------------------------------------------------------------+'
    fi
    if [[ -t 1 ]] && ! printenv NO_COLOR >/dev/null 2>&1 && [[ "$(printenv TERM || true)" != "dumb" ]]; then
        accent="$(printf '\033[38;5;81m')"
        muted="$(printf '\033[38;5;245m')"
        bold="$(printf '\033[1m')"
        reset="$(printf '\033[0m')"
    fi
    printf '\n  %sMENTORKIT%s  %s/ SELECCIÓN DE CONTEXTOS%s\n' "$bold$accent" "$reset" "$muted" "$reset"
    printf '  %sSelecciona dónde integrar MentorKit.%s\n\n' "$muted" "$reset"
    printf '  %s%s%s\n' "$muted" "$top" "$reset"
    for ((i=0; i<6; i++)); do
        case $i in
            0) icon='✦'; label='Claude Code'; detail='Agente CLI de Anthropic' ;;
            1) icon='◈'; label='OpenCode'; detail='IA de código open source' ;;
            2) icon='⌘'; label='Codex'; detail='Agente de código OpenAI' ;;
            3) icon='◉'; label='Cursor'; detail='Editor de código con IA' ;;
            4) icon='π'; label='Pi'; detail='Agente extensible de terminal' ;;
            5) icon='▣'; label='VS Code Copilot'; detail='GitHub Copilot para IDE' ;;
        esac
        if [[ "$charmap" != "UTF-8" ]]; then
            case $i in
                0) icon='*' ;; 1) icon='>' ;; 2) icon='#' ;;
                3) icon='o' ;; 4) icon='p' ;; 5) icon='+' ;;
            esac
        fi
        printf '  %s%s%s  %s%d%s  %s%-2s%s %-18s %s%-32s%s %s%s%s\n' \
            "$muted" "$vline" "$reset" "$accent" "$((i+1))" "$reset" "$accent" "$icon" "$reset" \
            "$label" "$muted" "$detail" "$reset" "$muted" "$vline" "$reset"
    done
    printf '  %s%s%s\n' "$muted" "$middle" "$reset"
    printf '  %s%s%s  %sA%s  Instalar los seis contextos                              %s%s%s\n' \
        "$muted" "$vline" "$reset" "$accent" "$reset" "$muted" "$vline" "$reset"
    printf '  %s%s%s\n\n' "$muted" "$bottom" "$reset"
    printf '  %sSELECCIÓN MÚLTIPLE%s  Separa los números con comas  %s·%s  Enter = todos\n' "$bold" "$reset" "$muted" "$reset"
}

CONTEXTS=(claude opencode codex cursor pi vscode)
CONTEXT_LABELS=("Claude Code" "OpenCode" "Codex" "Cursor" "Pi" "VS Code Copilot")
CONTEXT_DETAILS=("Agente CLI de Anthropic" "Agente open source" "Agente de código OpenAI" "Editor con IA" "Agente extensible" "GitHub Copilot")
CONTEXT_ICONS=("*" ">" "#" "o" "p" "+")
SELECTED_FLAGS=(1 1 1 1 1 1)
MENU_POINTER=">"; MENU_CHECK="x"; MENU_UP="UP"; MENU_DOWN="DOWN"
if [[ "$(locale charmap 2>/dev/null || true)" == "UTF-8" ]]; then MENU_POINTER="›"; MENU_CHECK="✓"; MENU_UP="↑"; MENU_DOWN="↓"; CONTEXT_ICONS=("✦" "◈" "⌘" "◉" "π" "▣"); fi

select_contexts() {
    local raw="${MENTORKIT_CONTEXTS:-}" i cursor=0 key rest marker checked token normalized
    if [[ -n "$raw" ]]; then
        raw="${raw// /}"; raw="${raw//;/,}"
        raw="$(printf '%s' "$raw" | tr '[:upper:]' '[:lower:]')"
        SELECTED_CONTEXTS=()
        if [[ "$raw" == all || "$raw" == a || "$raw" == '*' ]]; then SELECTED_CONTEXTS=("${CONTEXTS[@]}"); return; fi
        IFS=',' read -ra tokens <<< "$raw"
        for token in "${tokens[@]}"; do
            token="$(printf '%s' "$token" | tr '[:upper:]' '[:lower:]')"
            case "$token" in
                1|claude|claude-code) normalized=claude ;; 2|opencode|open-code) normalized=opencode ;;
                3|codex) normalized=codex ;; 4|cursor) normalized=cursor ;; 5|pi) normalized=pi ;;
                6|vscode|vs-code|copilot) normalized=vscode ;; *) fail "Contexto no válido: '$token'." ;;
            esac
            [[ " ${SELECTED_CONTEXTS[*]-} " == *" $normalized "* ]] || SELECTED_CONTEXTS+=("$normalized")
        done
    elif [[ -t 0 && -t 1 ]]; then
        while true; do
            printf '\033[2J\033[H\n  \033[1;36mMENTORKIT\033[0m  /  CONTEXTOS\n  \033[2m%s %s navegar   Space seleccionar   A todos   N ninguno   Enter confirmar\033[0m\n\n' "$MENU_UP" "$MENU_DOWN"
            for ((i=0; i<6; i++)); do
                marker=' '; (( i == cursor )) && marker="$MENU_POINTER"
                checked=' '; (( SELECTED_FLAGS[i] )) && checked="$MENU_CHECK"
                if (( i == cursor )); then
                    printf '  \033[1;36m%s [%s] %-2s %-18s\033[0m \033[90m%s\033[0m\n' "$marker" "$checked" "${CONTEXT_ICONS[i]}" "${CONTEXT_LABELS[i]}" "${CONTEXT_DETAILS[i]}"
                else
                    printf '  %s [%s] %-2s %-18s \033[90m%s\033[0m\n' "$marker" "$checked" "${CONTEXT_ICONS[i]}" "${CONTEXT_LABELS[i]}" "${CONTEXT_DETAILS[i]}"
                fi
            done
            IFS= read -rsn1 key || key=""
            if [[ "$key" == $'\x1b' ]]; then IFS= read -rsn2 -t 0.1 rest || rest=""; key+="$rest"; fi
            case "$key" in
                $'\x1b[A') (( cursor > 0 )) && cursor=$((cursor - 1)) ;;
                $'\x1b[B') (( cursor < 5 )) && cursor=$((cursor + 1)) ;;
                ' ') (( SELECTED_FLAGS[cursor] )) && SELECTED_FLAGS[cursor]=0 || SELECTED_FLAGS[cursor]=1 ;;
                a|A) SELECTED_FLAGS=(1 1 1 1 1 1) ;; n|N) SELECTED_FLAGS=(0 0 0 0 0 0) ;;
                '') break ;; q|Q) fail "Instalación cancelada." ;;
            esac
        done
        SELECTED_CONTEXTS=()
        for ((i=0; i<6; i++)); do (( SELECTED_FLAGS[i] )) && SELECTED_CONTEXTS+=("${CONTEXTS[i]}"); done
    else SELECTED_CONTEXTS=("${CONTEXTS[@]}"); fi
    ((${#SELECTED_CONTEXTS[@]} > 0)) || fail "Debes seleccionar al menos un contexto."
}
has_context() { [[ " ${SELECTED_CONTEXTS[*]-} " == *" $1 "* ]]; }

select_scope() {
    local cursor=0 key rest raw="${MENTORKIT_SCOPE:-}"
    if [[ -n "$raw" ]]; then
        raw="$(printf '%s' "$raw" | tr '[:upper:]' '[:lower:]')"
        case "$raw" in global|user) INSTALL_SCOPE=global ;; project|local) INSTALL_SCOPE=project ;; *) fail "MENTORKIT_SCOPE debe ser global o project." ;; esac
        return
    fi
    if [[ ! -t 0 || ! -t 1 ]]; then INSTALL_SCOPE=global; return; fi
    while true; do
        printf '\033[2J\033[H\n  \033[1;36mMENTORKIT\033[0m  /  INSTALACIÓN\n  \033[2mElige el alcance de la instalación.\033[0m\n\n'
        (( cursor == 0 )) && printf '  \033[1;36m%s Global - todos tus proyectos (recomendado)\033[0m\n' "$MENU_POINTER" || printf '    Global - todos tus proyectos\n'
        (( cursor == 1 )) && printf '  \033[1;36m%s Solo este proyecto\033[0m\n' "$MENU_POINTER" || printf '    Solo este proyecto\n'
        printf '\n  \033[2m%s %s navegar   Enter confirmar   Q cancelar\033[0m\n' "$MENU_UP" "$MENU_DOWN"
        IFS= read -rsn1 key || key=""
        if [[ "$key" == $'\x1b' ]]; then IFS= read -rsn2 -t 0.1 rest || rest=""; key+="$rest"; fi
        case "$key" in $'\x1b[A') (( cursor > 0 )) && cursor=$((cursor - 1)) ;; $'\x1b[B') (( cursor < 1 )) && cursor=$((cursor + 1)) ;; '') break ;; q|Q) fail "Instalación cancelada." ;; esac
    done
    INSTALL_SCOPE=global; (( cursor == 1 )) && INSTALL_SCOPE=project
}
select_scope
select_contexts
if [[ "$INSTALL_SCOPE" == project ]] && has_context opencode && [[ -e ".opencode" ]]; then fail ".opencode/ ya existe; se evita sobrescribir configuración."; fi
copy_global_tree() {
    local source="$1" destination="$2"
    [[ -d "$source" ]] || return 0
    mkdir -p "$destination"
    cp -R "$source/." "$destination/" || fail "No se pudo instalar $source."
}

# Install only the product payload. Development history, test fixtures and
# maintainer utilities are deliberately excluded from end-user installations.
copy_mentorkit_payload() {
    local source="$1" destination="$2" rel
    local -a files=(
        README.md
        constitution.template.md
        odd/CONTRACT.md
        odd/README.md
        odd/PERSISTENCE.md
        odd/knowledge/CONTRACT.md
        odd/knowledge/README.md
        odd/planning/CONTRACT.md
        odd/planning/README.md
        odd/planning/templates/implementation-plan.md
        odd/tasks/README.md
        odd/templates/task.md
        capabilities/catalog/README.md
        capabilities/runtime/CONTRACT.md
        capabilities/runtime/README.md
        capabilities/runtime/AUTHORIZATION-THREAT-MODEL.md
        capabilities/runtime/requirements-ui.txt
    )
    local -a directories=(
        skills
        capabilities/runtime/capabilities
    )
    mkdir -p "$destination"
    for rel in "${files[@]}"; do
        [[ -f "$source/$rel" ]] || continue
        mkdir -p "$destination/$(dirname "$rel")"
        cp "$source/$rel" "$destination/$rel" || fail "No se pudo instalar $source/$rel."
    done
    for rel in "${directories[@]}"; do
        copy_global_tree "$source/$rel" "$destination/$rel"
    done
}

copy_opencode_skills() {
    local source="$1" destination="$2" file relative
    [[ -d "$source" ]] || return 0
    while IFS= read -r -d '' file; do
        relative="${file#"$source"/}"
        case "$relative" in
            */CREATION-LOG.md|*/test-academic.md|*/test-pressure-*.md|*/find-polluter.sh)
                continue
                ;;
        esac
        mkdir -p "$destination/$(dirname "$relative")"
        cp "$file" "$destination/$relative" || fail "No se pudo instalar skill $relative."
    done < <(find "$source" -type f -print0)
}

copy_opencode_payload() {
    local source="$1" destination="$2" rel
    local -a files=(
        README.md
        mentorkit.py
        mentorkit_splash.py
        capabilities_mcp.py
        prd_extract.py
        requirements.lock
        install-mentorkit.sh
        install-mentorkit.ps1
        install-mentorkit.cmd
        mentorkit-verify.sh
        mentorkit-verify.ps1
        mentorkit-verify.cmd
        mentorkit-odd-task.sh
        mentorkit-odd-task.ps1
        mentorkit-odd-task.cmd
        mentorkit-python.sh
    )
    local -a directories=(skills agents)
    mkdir -p "$destination"
    for rel in "${files[@]}"; do
        [[ -f "$source/$rel" ]] || continue
        cp "$source/$rel" "$destination/$rel" || fail "No se pudo instalar $source/$rel."
    done
    for rel in "${directories[@]}"; do
        if [[ "$rel" == skills ]]; then
            copy_opencode_skills "$source/$rel" "$destination/$rel"
        else
            copy_global_tree "$source/$rel" "$destination/$rel"
        fi
    done
}
copy_vscode_file() {
    local source="$1" destination="$2"
    [[ -f "$source" ]] || return 0
    mkdir -p "$(dirname "$destination")"
    if [[ -e "$destination" ]]; then
        cmp -s "$source" "$destination" || fail "Conflicto con archivo existente de VS Code Copilot: $destination. No se sobrescribió."
    else
        cp "$source" "$destination" || fail "No se pudo instalar $destination."
    fi
}
copy_vscode_tree() {
    local source="$1" destination="$2" source_file relative target
    [[ -d "$source" ]] || return 0
    while IFS= read -r -d '' source_file; do
        relative="${source_file#"$source"/}"
        target="$destination/$relative"
        mkdir -p "$(dirname "$target")"
        if [[ -e "$target" ]]; then
            cmp -s "$source_file" "$target" || fail "Conflicto con archivo existente de VS Code Copilot: $target. No se sobrescribió."
        else
            cp "$source_file" "$target" || fail "No se pudo instalar $target."
        fi
    done < <(find "$source" -type f -print0)
}
if [[ "$INSTALL_SCOPE" == global ]]; then
    OPENCODE_HOME="${XDG_CONFIG_HOME:-$HOME/.config}/opencode"
    CLAUDE_HOME="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
    mkdir -p "$HOME/.mentorkit"
    copy_mentorkit_payload "$REPO_DIR/.mentorkit" "$HOME/.mentorkit"
    if has_context claude; then
        copy_global_tree "$REPO_DIR/.claude/skills" "$CLAUDE_HOME/skills"
        # Existing user instructions are valid state, not an installation error.
        if [[ ! -e "$CLAUDE_HOME/AGENTS.md" ]]; then
            cp "$REPO_DIR/AGENTS.md" "$CLAUDE_HOME/AGENTS.md" || fail "No se pudo instalar AGENTS.md en $CLAUDE_HOME."
        fi
        if [[ -f "$REPO_DIR/CLAUDE.md" && ! -e "$CLAUDE_HOME/CLAUDE.md" ]]; then
            cp "$REPO_DIR/CLAUDE.md" "$CLAUDE_HOME/CLAUDE.md" || fail "No se pudo instalar CLAUDE.md en $CLAUDE_HOME."
        fi
    fi
    if has_context opencode; then
        mkdir -p "$OPENCODE_HOME"
        if [[ ! -e "$OPENCODE_HOME/AGENTS.md" ]]; then cp "$REPO_DIR/AGENTS.md" "$OPENCODE_HOME/AGENTS.md"; fi
        copy_opencode_skills "$REPO_DIR/.opencode/skills" "$OPENCODE_HOME/skills"
        copy_global_tree "$REPO_DIR/.opencode/agents" "$OPENCODE_HOME/agents"
        for managed_file in mentorkit.py mentorkit_splash.py capabilities_mcp.py prd_extract.py requirements.lock install-mentorkit.sh install-mentorkit.ps1 mentorkit-verify.sh mentorkit-verify.ps1; do
            [[ -f "$REPO_DIR/.opencode/$managed_file" ]] && cp -f "$REPO_DIR/.opencode/$managed_file" "$OPENCODE_HOME/$managed_file"
        done
    fi
    if has_context codex; then
        CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
        copy_global_tree "$REPO_DIR/.agents/skills" "$HOME/.agents/skills"
        mkdir -p "$CODEX_HOME"
        # Do not let a pre-existing Codex AGENTS.md turn the whole install into exit 1.
        if [[ ! -e "$CODEX_HOME/AGENTS.md" ]]; then
            cp "$REPO_DIR/AGENTS.md" "$CODEX_HOME/AGENTS.md" || fail "No se pudo instalar AGENTS.md en $CODEX_HOME."
        fi
    fi
    if has_context cursor; then copy_global_tree "$REPO_DIR/.cursor" "$HOME/.cursor"; copy_global_tree "$REPO_DIR/.agents/skills" "$HOME/.cursor/skills"; fi
    if has_context pi; then PI_HOME="${PI_CODING_AGENT_DIR:-$HOME/.pi/agent}"; copy_global_tree "$REPO_DIR/.agents/skills" "$PI_HOME/skills"; fi
    if has_context vscode; then copy_vscode_tree "$REPO_DIR/.github/skills" "$HOME/.copilot/skills"; copy_vscode_tree "$REPO_DIR/.github/agents" "$HOME/.copilot/agents"; copy_vscode_file "$REPO_DIR/.github/copilot-instructions.md" "$HOME/.copilot/instructions/mentorkit.instructions.md"; fi
    printf '{"scope":"global","contexts":[' > "$HOME/.mentorkit/install.json"
    for i in "${!SELECTED_CONTEXTS[@]}"; do [[ "$i" -gt 0 ]] && printf ',' >> "$HOME/.mentorkit/install.json"; printf '"%s"' "${SELECTED_CONTEXTS[$i]}" >> "$HOME/.mentorkit/install.json"; done
    printf '],"branch":"%s"}\n' "$BRANCH" >> "$HOME/.mentorkit/install.json"
else
    if [[ -d "$REPO_DIR/.mentorkit" ]]; then copy_mentorkit_payload "$REPO_DIR/.mentorkit" ".mentorkit"; fi
    [[ -f "$REPO_DIR/AGENTS.md" ]] && cp "$REPO_DIR/AGENTS.md" "./"
    if has_context claude; then [[ -f "$REPO_DIR/CLAUDE.md" ]] && cp "$REPO_DIR/CLAUDE.md" "./"; [[ -d "$REPO_DIR/.claude" ]] && cp -R "$REPO_DIR/.claude" "./"; fi
    if has_context opencode; then copy_opencode_payload "$REPO_DIR/.opencode" ".opencode"; fi
    if has_context cursor; then [[ -d "$REPO_DIR/.cursor" ]] && cp -R "$REPO_DIR/.cursor" "./"; fi
    if has_context codex || has_context pi; then [[ -d "$REPO_DIR/.agents" ]] && cp -R "$REPO_DIR/.agents" "./"; fi
    if has_context pi; then [[ -d "$REPO_DIR/.pi" ]] && cp -R "$REPO_DIR/.pi" "./"; fi
    if has_context vscode; then
        copy_vscode_file "$REPO_DIR/.github/copilot-instructions.md" ".github/copilot-instructions.md"
        for dir in agents skills; do copy_vscode_tree "$REPO_DIR/.github/$dir" ".github/$dir"; done
    fi
    mkdir -p .mentorkit; printf '{"scope":"project","contexts":[' > .mentorkit/install.json
    for i in "${!SELECTED_CONTEXTS[@]}"; do [[ "$i" -gt 0 ]] && printf ',' >> .mentorkit/install.json; printf '"%s"' "${SELECTED_CONTEXTS[$i]}" >> .mentorkit/install.json; done
    printf '],"branch":"%s"}\n' "$BRANCH" >> .mentorkit/install.json
fi
if has_context opencode; then
    MCP_CLIENTS=(); for client in claude codex opencode cursor; do has_context "$client" && MCP_CLIENTS+=("$client"); done
    export MENTORKIT_MCP_CLIENTS="$(IFS=,; echo "${MCP_CLIENTS[*]}")"
    if [[ "$INSTALL_SCOPE" == global ]]; then
        export MENTORKIT_RUNTIME_DIR="$HOME/.mentorkit" MENTORKIT_OPENCODE_DIR="$OPENCODE_HOME"
        (cd "$OPENCODE_HOME" && bash "$OPENCODE_HOME/install-mentorkit.sh") || fail "El runtime OpenCode global no pudo completar la instalación/verificación."
    else
        bash ".opencode/install-mentorkit.sh" || fail "El runtime OpenCode no pudo completar la instalación/verificación."
    fi
fi
echo -e "  \033[0;32mAdaptadores instalados:${RESET} ${SELECTED_CONTEXTS[*]}"

# ---------------------------------------------------------------------------
# Welcome splash — only reached after every installation step succeeds.
#
# Nothing is hand-padded: every row is measured and padded to the same inner
# width, so the frame stays aligned whatever the content length.
#   - UTF-8 locale  -> rounded box drawing and accented copy
#   - other locales -> pure ASCII frame and copy (never mis-measured)
#   - truecolor / 256 / 16 colours; plain text when stdout is not a TTY or
#     NO_COLOR is set
#   - terminals narrower than 66 columns get a frameless compact layout
# ---------------------------------------------------------------------------

# _sp_fg <truecolor "r;g;b"> <256-colour index> <16-colour SGR code>
_sp_fg() {
    case "$_SP_COLOR" in
        3) printf '\033[38;2;%sm' "$1" ;;
        2) printf '\033[38;5;%sm' "$2" ;;
        1) printf '\033[%sm' "$3" ;;
    esac
}

# _sp_fit <max> <text> — keeps the tail of text when it is too long.
_sp_fit() {
    local max="$1" s="$2"
    if (( ${#s} > max )); then s="...${s: -$(( max - 3 ))}"; fi
    printf '%s' "$s"
}

# _sp_rule <left corner> <right corner>
_sp_rule() {
    printf '  %s%s%s%s%s\n' "$_SP_FRAME" "$1" "$_SP_HLINE" "$2" "$_SP_RESET"
}

# _sp_row <left pad> <visible length> <styled content>
_sp_row() {
    local lp="$1" len="$2" content="$3" rp
    rp=$(( _SP_W - lp - len ))
    if (( rp < 0 )); then rp=0; fi
    printf '  %s%s%s%*s%s%*s%s%s%s\n' \
        "$_SP_FRAME" "$_SP_V" "$_SP_RESET" \
        "$lp" "" "$content" "$rp" "" \
        "$_SP_FRAME" "$_SP_V" "$_SP_RESET"
}

show_success_splash() {
    local cols loc probe framed=1 i r g project origin msg url
    local tl tr bl br ml mr check
    local bold="" label accent ok row_color line
    local lw=13                       # label column width
    local ESC=$'\033'
    local -a art=() steps=() g256=(81 75 69 63 99)

    # --- terminal capabilities ------------------------------------------------
    cols="${COLUMNS:-}"
    [[ "$cols" =~ ^[0-9]+$ ]] || cols="$(tput cols 2>/dev/null || true)"
    [[ "$cols" =~ ^[0-9]+$ ]] || cols=80

    loc="${LC_ALL:-${LC_CTYPE:-${LANG:-}}}"
    case "$loc" in
        *[Uu][Tt][Ff]-8*|*[Uu][Tt][Ff]8*) _SP_UTF8=1 ;;
        *) _SP_UTF8=0 ;;
    esac
    # A UTF-8 locale name is not proof: when that locale is not installed, bash
    # falls back to byte counting and every multibyte glyph would be mis-measured.
    probe='·'
    if (( _SP_UTF8 )) && (( ${#probe} != 1 )); then _SP_UTF8=0; fi

    if [[ -n "${NO_COLOR:-}" || ! -t 1 || "${TERM:-dumb}" == "dumb" ]]; then
        _SP_COLOR=0
    elif [[ "${COLORTERM:-}" == *truecolor* || "${COLORTERM:-}" == *24bit* ]]; then
        _SP_COLOR=3
    elif [[ "${TERM:-}" == *256color* ]]; then
        _SP_COLOR=2
    else
        _SP_COLOR=1
    fi

    # --- tech palette: midnight navy, electric blue, violet, clear success status --
    _SP_RESET=""
    if (( _SP_COLOR > 0 )); then _SP_RESET="${ESC}[0m"; bold="${ESC}[1m"; fi
    _SP_FRAME="$(_sp_fg '30;64;96' 238 24)"
    label="$(_sp_fg '203;213;225' 252 37)"
    accent="$(_sp_fg '56;189;248' 39 36)"
    purple="$(_sp_fg '139;92;246' 135 35)"
    ok="$(_sp_fg '134;239;172' 120 32)"

    # --- copy and frame glyphs --------------------------------------------------
    if (( _SP_UTF8 )); then
        tl='╭'; tr='╮'; bl='╰'; br='╯'; ml='├'; mr='┤'; _SP_V='│'; _SP_H='─'
        check='✓'; msg='Instalación completada'
    else
        tl='+'; tr='+'; bl='+'; br='+'; ml='+'; mr='+'; _SP_V='|'; _SP_H='-'
        check='OK'; msg='Instalacion completada'
    fi

    # --- geometry ----------------------------------------------------------------
    if (( cols >= 66 )); then
        _SP_W=66
    else
        framed=0; _SP_W=$(( cols - 4 )); (( _SP_W < 30 )) && _SP_W=30
        tl=''; tr=''; bl=''; br=''; ml=''; mr=''; _SP_V=''
    fi
    _SP_HLINE=""
    for (( i = 0; i < _SP_W; i++ )); do _SP_HLINE+="$_SP_H"; done

    project="$(_sp_fit $(( _SP_W - lw - 6 )) "$(pwd)")"
    origin="$(_sp_fit $(( _SP_W - lw - 6 )) "${REPO} @ ${BRANCH}")"
    url="github.com/${REPO}"
    local tagline='ODD  ·  INGENIERÍA DE SOFTWARE AGÉNTICA'
    (( _SP_UTF8 )) || tagline='ODD  |  INGENIERIA DE SOFTWARE AGENTICA'

    # --- wordmark ------------------------------------------------------------------
    art=(
        " __  __            _             _  ___ _"
        "|  \/  | ___ _ __ | |_ ___  _ __| |/ (_) |_"
        "| |\/| |/ _ \\ '_ \\| __/ _ \\| '__| ' /| | __|"
        "| |  | |  __/ | | | || (_) | |  | . \\| | |_"
        "|_|  |_|\\___|_| |_|\\__\\___/|_|  |_|\\_\\_|\\__|"
    )
    local art_w=0
    for line in "${art[@]}"; do
        if (( ${#line} > art_w )); then art_w=${#line}; fi
    done

    # --- render ---------------------------------------------------------------------
    echo ""
    if (( framed )); then _sp_rule "$tl" "$tr"; else _sp_rule "" ""; fi
    _sp_row 0 0 ""

    # Neural-network motif: center each row using its real visible width.
    local network_top network_mid network_bottom network_left
    if (( _SP_UTF8 )); then
        network_top='◇────●────◇       ◇────●────◇'
        network_mid='   ╲   ╱           ╲   ╱'
        network_bottom='    ●───────────────●'
    else
        network_top='o----+----o       o----+----o'
        network_mid='   \\   /           \\   /'
        network_bottom='    +---------------+'
    fi
    network_left=$(( (_SP_W - ${#network_top}) / 2 ))
    _sp_row "$network_left" "${#network_top}" "${accent}${network_top}${_SP_RESET}"
    network_left=$(( (_SP_W - ${#network_mid}) / 2 ))
    _sp_row "$network_left" "${#network_mid}" "${purple}${network_mid}${_SP_RESET}"
    network_left=$(( (_SP_W - ${#network_bottom}) / 2 ))
    _sp_row "$network_left" "${#network_bottom}" "${accent}${network_bottom}${_SP_RESET}"
    _sp_row 0 0 ""

    if (( framed )); then
        for (( i = 0; i < ${#art[@]}; i++ )); do
            r=$(( 56 + 73 * i / 4 )); g=$(( 189 - 49 * i / 4 ))
            row_color="$(_sp_fg "${r};${g};248" "${g256[$i]}" 36)"
            _sp_row $(( (_SP_W - art_w) / 2 )) "${#art[$i]}" "${row_color}${bold}${art[$i]}${_SP_RESET}"
        done
    else
        _sp_row 3 9 "${accent}${bold}MentorKit${_SP_RESET}"
    fi

    _sp_row 0 0 ""
    _sp_row $(( (_SP_W - ${#tagline}) / 2 )) "${#tagline}" "${label}${tagline}${_SP_RESET}"
    _sp_row 0 0 ""
    if (( framed )); then _sp_rule "$ml" "$mr"; else _sp_rule "" ""; fi
    _sp_row 0 0 ""
    _sp_row 3 $(( ${#check} + 2 + ${#msg} )) "${ok}${bold}${check}${_SP_RESET}  ${bold}${msg}${_SP_RESET}"
    _sp_row 0 0 ""
    _sp_row 3 $(( lw + ${#origin} )) "${label}$(printf '%-*s' "$lw" 'Origen')${_SP_RESET}${origin}"
    _sp_row 3 $(( lw + ${#project} )) "${label}$(printf '%-*s' "$lw" 'Proyecto')${_SP_RESET}${project}"
    _sp_row 0 0 ""
    if (( framed )); then _sp_rule "$ml" "$mr"; else _sp_rule "" ""; fi
    _sp_row 0 0 ""
    _sp_row 3 12 "${accent}${bold}TU FLUJO ODD${_SP_RESET}"
    _sp_row 0 0 ""

    steps=(
        'Autoriza y explora el cambio antes de actuar.'
        'Planifica e implementa con el proceso adecuado.'
        'Verifica la evidencia y cierra la entrega.'
    )
    for (( i = 0; i < ${#steps[@]}; i++ )); do
        _sp_row 3 $(( 4 + ${#steps[$i]} )) "${accent}0$(( i + 1 ))${_SP_RESET}  ${steps[$i]}"
    done

    _sp_row 0 0 ""
    if (( framed )); then _sp_rule "$ml" "$mr"; else _sp_rule "" ""; fi
    _sp_row 3 $(( lw + ${#url} )) "${label}$(printf '%-*s' "$lw" 'Repositorio')${_SP_RESET}${accent}${url}${_SP_RESET}"
    if (( framed )); then _sp_rule "$bl" "$br"; else _sp_rule "" ""; fi
    echo ""
}

show_graphical_success_splash() {
    local runtime_dir python_exe="" splash_script contexts candidate
    local candidates=()
    [[ "${MENTORKIT_SPLASH_MODE:-graphical}" != "terminal" ]] || return 1

    # This is an installer feature, not an OpenCode adapter feature. Use the
    # temporary release payload so it works with every adapter selection.
    splash_script="$REPO_DIR/.opencode/mentorkit_splash.py"
    [[ -f "$splash_script" ]] || return 1

    # System Python is preferred because uv standalone builds may omit Tk.
    for candidate in python3 python; do
        if command -v "$candidate" >/dev/null 2>&1; then
            candidates+=("$(command -v "$candidate")")
        fi
    done
    if [[ "$INSTALL_SCOPE" == global ]]; then
        runtime_dir="${MENTORKIT_RUNTIME_DIR:-$HOME/.mentorkit}"
    else
        runtime_dir="${MENTORKIT_RUNTIME_DIR:-$PWD/.mentorkit}"
    fi
    [[ ! -x "$runtime_dir/venv/bin/python" ]] || candidates+=("$runtime_dir/venv/bin/python")
    [[ ! -x "$runtime_dir/venv/Scripts/python.exe" ]] || candidates+=("$runtime_dir/venv/Scripts/python.exe")

    for candidate in "${candidates[@]}"; do
        if "$candidate" -c 'import tkinter' >/dev/null 2>&1; then
            python_exe="$candidate"
            break
        fi
    done
    [[ -n "$python_exe" ]] || return 1

    contexts="${SELECTED_CONTEXTS[*]}"
    "$python_exe" "$splash_script" --repo "$REPO" --branch "$BRANCH" \
        --project "$PWD" --contexts "$contexts" --version "v1.0.0"
}

# Preserve the complete terminal summary regardless of whether the
# graphical window is available. The GUI is an additional presentation layer.
show_success_splash
if ! show_graphical_success_splash; then
    :
fi
