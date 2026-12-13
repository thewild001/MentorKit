# MentorKit - native PowerShell bootstrap for Windows.
$ErrorActionPreference = "Stop"
$Repo = "thewild001/MentorKit"
$Branch = if ($env:MENTORKIT_BRANCH) { $env:MENTORKIT_BRANCH } else { "main" }
$Tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("mentorkit-" + [guid]::NewGuid().ToString("N"))
$Zip = Join-Path $Tmp "repo.zip"
New-Item -ItemType Directory -Path $Tmp -Force | Out-Null
try {
  $url = if ($env:MENTORKIT_COMMIT) { "https://github.com/$Repo/archive/$($env:MENTORKIT_COMMIT).zip" } else { "https://github.com/$Repo/zipball/refs/heads/$Branch" }
  Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $Zip
  Expand-Archive -Path $Zip -DestinationPath $Tmp -Force
  $root = Get-ChildItem $Tmp -Directory | Where-Object {
    Test-Path (Join-Path $_.FullName ".opencode/install-mentorkit.ps1")
  } | Select-Object -First 1
  if (-not $root) { throw "El release no contiene un bootstrap MentorKit valido." }
  if (-not (Test-Path (Join-Path $root.FullName ".opencode/mentorkit.py"))) {
    throw ("El release de '$Branch' es anterior a este bootstrap (no incluye .opencode/mentorkit.py). " +
           "Indica una rama con la migracion ODD mediante MENTORKIT_BRANCH.")
  }

  $contexts = @("claude","opencode","codex","cursor","pi","vscode")
  $labels = @("Claude Code","OpenCode","Codex","Cursor","Pi","VS Code Copilot")
  $details = @("Agente CLI de Anthropic","Agente open source","Agente de codigo OpenAI","Editor con IA","Agente extensible","GitHub Copilot")
  $icons = @("*",">","#","o","p","+")
  function Read-ArrowMenu([string]$Title, [string[]]$Items, [bool]$Multi, [int[]]$Initial, [string[]]$Descriptions = @(), [string[]]$Icons = @()) {
    $selected = @($Initial)
    $cursor = 0
    $utf8 = $false
    try { $utf8 = ([Console]::OutputEncoding.CodePage -eq 65001) } catch { }
    if ($utf8) {
      $up = [string][char]0x2191; $down = [string][char]0x2193
      $pointer = [string][char]0x203A; $tick = [string][char]0x2713
      if ($Multi) { $icons = @([string][char]0x2726,[string][char]0x25C8,[string][char]0x2318,[string][char]0x25C9,[string][char]0x03C0,[string][char]0x25A3) }
    } else { $up = "UP"; $down = "DOWN"; $pointer = ">"; $tick = "x" }
    while ($true) {
      try { [Console]::Clear() } catch { Clear-Host }
      Write-Host ""
      Write-Host "  MENTORKIT  / $Title" -ForegroundColor Cyan
      Write-Host ("  {0} {1} navegar   " -f $up,$down) -NoNewline -ForegroundColor DarkGray
      if ($Multi) { Write-Host "Space seleccionar   A todos   N ninguno   " -NoNewline -ForegroundColor DarkGray }
      Write-Host "Enter confirmar   Q cancelar" -ForegroundColor DarkGray
      Write-Host ""
      for ($i=0; $i -lt $Items.Count; $i++) {
        $mark = if ($i -eq $cursor) { $pointer } else { " " }
        $check = if ($Multi -and ($selected -contains $i)) { $tick } elseif ($Multi) { " " } else { "" }
        $color = if ($i -eq $cursor) { "Cyan" } else { "Gray" }
        $description = if ($Descriptions.Count -gt $i) { $Descriptions[$i] } else { "" }
        $glyph = if ($Icons.Count -gt $i) { $Icons[$i] } else { "" }
        Write-Host ("  {0} [{1}] {2,-2} {3,-18} {4}" -f $mark,$check,$glyph,$Items[$i],$description) -ForegroundColor $color
      }
      $key = [Console]::ReadKey($true)
      switch ($key.Key) {
        UpArrow { if ($cursor -gt 0) { $cursor-- } }
        DownArrow { if ($cursor -lt ($Items.Count - 1)) { $cursor++ } }
        Spacebar { if ($Multi) { if ($selected -contains $cursor) { $selected = @($selected | Where-Object { $_ -ne $cursor }) } else { $selected += $cursor } } }
        A { if ($Multi) { $selected = @(0..($Items.Count - 1)) } }
        N { if ($Multi) { $selected = @() } }
        Enter { if (-not $Multi) { return $cursor }; if ($selected.Count -gt 0) { return @($selected | Sort-Object -Unique) } }
        Q { throw "Instalacion cancelada por el usuario." }
      }
    }
  }
  $scope = $env:MENTORKIT_SCOPE
  if ([string]::IsNullOrWhiteSpace($scope)) {
    if ([Environment]::UserInteractive -and -not [Console]::IsInputRedirected) {
      $scopeIndex = Read-ArrowMenu "ALCANCE DE INSTALACION" @("Global - todos tus proyectos (recomendado)","Solo este proyecto") $false @()
      $scope = if ($scopeIndex -eq 0) { "global" } else { "project" }
    } else { $scope = "global" }
  }
  if ($scope -notin @("global","project","user","local")) { throw "MENTORKIT_SCOPE debe ser global o project." }
  if ($scope -in @("user","global")) { $scope = "global" } else { $scope = "project" }

  $raw = $env:MENTORKIT_CONTEXTS
  if ([string]::IsNullOrWhiteSpace($raw)) {
    if ([Environment]::UserInteractive -and -not [Console]::IsInputRedirected) {
      $indices = Read-ArrowMenu "CONTEXTOS" $labels $true @(0..5) $details $icons
      $selected = @($indices | ForEach-Object { $contexts[$_] })
    } else { $selected = @($contexts) }
  } elseif ($raw -match '^(all|a|\*)$') { $selected = @($contexts) }
  else {
    $selected = @()
    foreach ($token in ($raw.Replace(" ","").Replace(";",",") -split "," | Where-Object { $_ })) {
      switch ($token.ToLowerInvariant()) {
        { $_ -in @("1","claude","claude-code") } { $name="claude"; break }
        { $_ -in @("2","opencode","open-code") } { $name="opencode"; break }
        { $_ -in @("3","codex") } { $name="codex"; break }
        { $_ -in @("4","cursor") } { $name="cursor"; break }
        { $_ -in @("5","pi") } { $name="pi"; break }
        { $_ -in @("6","vscode","vs-code","copilot") } { $name="vscode"; break }
        default { throw "Contexto no valido: '$token'." }
      }
      if ($name -notin $selected) { $selected += $name }
    }
  }
  if ($selected.Count -eq 0) { throw "Debes seleccionar al menos un contexto." }
  if (($scope -eq "project") -and ($selected -contains "opencode") -and (Test-Path ".opencode")) { throw ".opencode ya existe; se evita sobrescribir configuracion existente." }
  Write-Host ("Alcance: {0} | Contextos: {1}" -f $scope,($selected -join ", ")) -ForegroundColor Cyan

  function Copy-TreeManaged([string]$Source,[string]$Destination) {
    if (-not (Test-Path $Source)) { return }
    New-Item -ItemType Directory -Path $Destination -Force | Out-Null
    Get-ChildItem -LiteralPath $Source -Force | ForEach-Object {
      $target = Join-Path $Destination $_.Name
      if ($_.PSIsContainer) { Copy-TreeManaged $_.FullName $target }
      else { Copy-Item -LiteralPath $_.FullName -Destination $target -Force }
    }
  }
  function Copy-VSCodeFileIfUnchanged([string]$Source,[string]$Destination) {
    if (-not (Test-Path -LiteralPath $Source -PathType Leaf)) { return }
    $parent = Split-Path -Parent $Destination
    if ($parent) { New-Item -ItemType Directory -Path $parent -Force | Out-Null }
    if (Test-Path -LiteralPath $Destination -PathType Leaf) {
      $sourceHash = (Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash
      $targetHash = (Get-FileHash -LiteralPath $Destination -Algorithm SHA256).Hash
      if ($sourceHash -ne $targetHash) { throw "Conflicto con archivo existente de VS Code Copilot: $Destination. No se sobrescribio." }
      return
    }
    Copy-Item -LiteralPath $Source -Destination $Destination
  }
  function Copy-VSCodeTreeIfUnchanged([string]$Source,[string]$Destination) {
    if (-not (Test-Path -LiteralPath $Source -PathType Container)) { return }
    $sourceRoot = [IO.Path]::GetFullPath($Source).TrimEnd([char[]]@([IO.Path]::DirectorySeparatorChar,[IO.Path]::AltDirectorySeparatorChar)) + [IO.Path]::DirectorySeparatorChar
    Get-ChildItem -LiteralPath $Source -File -Recurse -Force | ForEach-Object {
      $relative = $_.FullName.Substring($sourceRoot.Length)
      $target = Join-Path $Destination $relative
      Copy-VSCodeFileIfUnchanged $_.FullName $target
    }
  }
  if ($scope -eq "global") {
    $configHome = if ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } else { Join-Path $HOME ".config" }
    $globalOpenCode = Join-Path $configHome "opencode"
    $claudeHome = if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $HOME ".claude" }
    $homeKit = Join-Path $HOME ".mentorkit"
    Copy-TreeManaged (Join-Path $root.FullName ".mentorkit") $homeKit
    if ($selected -contains "claude") {
      Copy-TreeManaged (Join-Path $root.FullName ".claude/skills") (Join-Path $claudeHome "skills")
      if (-not (Test-Path (Join-Path $claudeHome "AGENTS.md"))) { New-Item -ItemType Directory -Path $claudeHome -Force | Out-Null; Copy-Item (Join-Path $root.FullName "AGENTS.md") (Join-Path $claudeHome "AGENTS.md") }
      $claudeDoc = Join-Path $claudeHome "CLAUDE.md"
      if ((Test-Path (Join-Path $root.FullName "CLAUDE.md")) -and -not (Test-Path $claudeDoc)) { New-Item -ItemType Directory -Path (Split-Path $claudeDoc) -Force | Out-Null; Copy-Item (Join-Path $root.FullName "CLAUDE.md") $claudeDoc }
    }
    if ($selected -contains "opencode") {
      New-Item -ItemType Directory -Path $globalOpenCode -Force | Out-Null
      $openCodeAgents = Join-Path $globalOpenCode "AGENTS.md"
      if (-not (Test-Path $openCodeAgents)) { Copy-Item (Join-Path $root.FullName "AGENTS.md") $openCodeAgents }
      foreach ($managedDir in @("skills","agents")) { Copy-TreeManaged (Join-Path $root.FullName (".opencode/" + $managedDir)) (Join-Path $globalOpenCode $managedDir) }
      foreach ($managedFile in @("mentorkit.py","capabilities_mcp.py","prd_extract.py","requirements.in","requirements.lock","install-mentorkit.ps1","install-mentorkit.sh","mentorkit-verify.ps1","mentorkit-verify.sh")) {
        $sourceFile = Join-Path $root.FullName (".opencode/" + $managedFile)
        if (Test-Path $sourceFile) { Copy-Item -LiteralPath $sourceFile -Destination (Join-Path $globalOpenCode $managedFile) -Force }
      }
    }
    if ($selected -contains "codex") {
      Copy-TreeManaged (Join-Path $root.FullName ".agents/skills") (Join-Path $HOME ".agents/skills")
      $codexHome = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME ".codex" }; New-Item -ItemType Directory -Path $codexHome -Force | Out-Null
      if (-not (Test-Path (Join-Path $codexHome "AGENTS.md"))) { Copy-Item (Join-Path $root.FullName "AGENTS.md") (Join-Path $codexHome "AGENTS.md") }
    }
    if ($selected -contains "cursor") { Copy-TreeManaged (Join-Path $root.FullName ".cursor") (Join-Path $HOME ".cursor"); Copy-TreeManaged (Join-Path $root.FullName ".agents/skills") (Join-Path $HOME ".cursor/skills") }
    if ($selected -contains "pi") { $piHome = if ($env:PI_CODING_AGENT_DIR) { $env:PI_CODING_AGENT_DIR } else { Join-Path $HOME ".pi/agent" }; Copy-TreeManaged (Join-Path $root.FullName ".agents/skills") (Join-Path $piHome "skills") }
    if ($selected -contains "vscode") {
      Copy-VSCodeTreeIfUnchanged (Join-Path $root.FullName ".github/skills") (Join-Path $HOME ".copilot/skills")
      Copy-VSCodeTreeIfUnchanged (Join-Path $root.FullName ".github/agents") (Join-Path $HOME ".copilot/agents")
      $copilotInstructions = Join-Path $root.FullName ".github/copilot-instructions.md"
      Copy-VSCodeFileIfUnchanged $copilotInstructions (Join-Path $HOME ".copilot/instructions/mentorkit.instructions.md")
    }
    @{ scope="global"; contexts=$selected; branch=$Branch } | ConvertTo-Json -Depth 3 | Set-Content -Encoding UTF8 (Join-Path $homeKit "install.json")
  } else {
    $shared=Join-Path $root.FullName ".mentorkit"
    if (Test-Path $shared) { New-Item -ItemType Directory -Path ".mentorkit" -Force | Out-Null; Copy-Item (Join-Path $shared "*") ".mentorkit" -Recurse -Force }
    $agents=Join-Path $root.FullName "AGENTS.md"; if (Test-Path $agents) { Copy-Item $agents "." -Force }
    if ($selected -contains "opencode") { $make=Join-Path $root.FullName "Makefile"; if (Test-Path $make) { Copy-Item $make "." -Force } }
    if ($selected -contains "claude") { foreach ($f in @("CLAUDE.md",".claude")) { $src=Join-Path $root.FullName $f; if (Test-Path $src) { Copy-Item $src "." -Recurse -Force } } }
    if ($selected -contains "opencode") { Copy-Item (Join-Path $root.FullName ".opencode") "." -Recurse }
    if ($selected -contains "cursor") { $src=Join-Path $root.FullName ".cursor"; if (Test-Path $src) { Copy-Item $src "." -Recurse } }
    if (($selected -contains "codex") -or ($selected -contains "pi")) { $src=Join-Path $root.FullName ".agents"; if (Test-Path $src) { Copy-Item $src "." -Recurse } }
    if ($selected -contains "pi") { $src=Join-Path $root.FullName ".pi"; if (Test-Path $src) { Copy-Item $src "." -Recurse } }
    if ($selected -contains "vscode") {
      $copilotInstructions=Join-Path $root.FullName ".github/copilot-instructions.md"
      Copy-VSCodeFileIfUnchanged $copilotInstructions ".github/copilot-instructions.md"
      foreach ($d in @("agents","skills")) {
        $src=Join-Path $root.FullName (".github/" + $d)
        Copy-VSCodeTreeIfUnchanged $src (".github/" + $d)
      }
    }
    New-Item -ItemType Directory -Path ".mentorkit" -Force | Out-Null
    @{ scope="project"; contexts=$selected; branch=$Branch } | ConvertTo-Json -Depth 3 | Set-Content -Encoding UTF8 ".mentorkit/install.json"
  }

  $mcpClients = @($selected | Where-Object { $_ -in @("claude","codex","opencode","cursor") })
  if ($selected -contains "opencode") {
    $env:MENTORKIT_MCP_CLIENTS = $mcpClients -join ","
    if ($scope -eq "global") {
      $env:MENTORKIT_RUNTIME_DIR = Join-Path $HOME ".mentorkit"
      $env:MENTORKIT_OPENCODE_DIR = $globalOpenCode
      Push-Location $env:MENTORKIT_OPENCODE_DIR
      try { & (Join-Path $env:MENTORKIT_OPENCODE_DIR "install-mentorkit.ps1") } finally { Pop-Location }
    } else { & (Join-Path ".opencode" "install-mentorkit.ps1") }
    if ($LASTEXITCODE -ne 0) { throw "El runtime OpenCode no pudo completar la instalacion/verificacion." }
  }
  Write-Host ("Adaptadores instalados: " + ($selected -join ", "))
  # Single splash. Source stays ASCII (Windows PowerShell 5.1 reads BOM-less files as ANSI):
  # glyphs are built from code points, and plain ASCII is used unless the console is UTF-8.
  # Every row is measured and padded to the same inner width, so the frame always aligns.
  $W = 66
  $utf8 = $false
  try { $utf8 = ([Console]::OutputEncoding.CodePage -eq 65001) } catch { }
  if ($utf8) {
    $H = [string][char]0x2500; $V = [string][char]0x2502
    $TL = [string][char]0x256D; $TR = [string][char]0x256E; $BL = [string][char]0x2570; $BR = [string][char]0x256F
    $ML = [string][char]0x251C; $MR = [string][char]0x2524
    $OK = [string][char]0x2713; $DOT = [string][char]0xB7
    $msg = "Instalaci" + [char]0xF3 + "n completada"
  } else {
    $H = '-'; $V = '|'
    $TL = '+'; $TR = '+'; $BL = '+'; $BR = '+'; $ML = '+'; $MR = '+'
    $OK = 'OK'; $DOT = '|'
    $msg = 'Instalacion completada'
  }
  function Fit([string]$Text, [int]$Max) {
    if ($Text.Length -gt $Max) { return "..." + $Text.Substring($Text.Length - ($Max - 3)) }
    return $Text
  }
  function Rule([string]$Left, [string]$Right) {
    Write-Host ("  " + $Left + ($H * $W) + $Right) -ForegroundColor DarkGray
  }
  function Row([string]$Text = "", [string]$Color = "Gray", [switch]$Center) {
    $Text = Fit $Text ($W - 2)
    if ($Center) { $lp = [int][Math]::Floor(($W - $Text.Length) / 2) } else { $lp = 3 }
    $rp = $W - $lp - $Text.Length
    if ($rp -lt 0) { $rp = 0 }
    Write-Host ("  " + $V) -NoNewline -ForegroundColor DarkGray
    Write-Host ((" " * $lp) + $Text + (" " * $rp)) -NoNewline -ForegroundColor $Color
    Write-Host $V -ForegroundColor DarkGray
  }
  $art = @(
    ' __  __            _             _  ___ _',
    '|  \/  | ___ _ __ | |_ ___  _ __| |/ (_) |_',
    '| |\/| |/ _ \ ''_ \| __/ _ \| ''__| '' /| | __|',
    '| |  | |  __/ | | | || (_) | |  | . \| | |_',
    '|_|  |_|\___|_| |_|\__\___/|_|  |_|\_\_|\__|'
  )
  $artW = ($art | ForEach-Object { $_.Length } | Measure-Object -Maximum).Maximum
  $project = Fit (Get-Location).Path ($W - 18)
  $origin = Fit "$Repo @ $Branch" ($W - 18)
  Write-Host ""
  Rule $TL $TR
  Row
  foreach ($line in $art) { Row ((" " * [int][Math]::Floor(($W - $artW) / 2)) + $line.PadRight($artW)) Cyan }
  Row
  Row ("ORGANIC-DRIVEN DEVELOPMENT  $DOT  ODD") DarkCyan -Center
  Row
  Rule $ML $MR
  Row
  Row ("$OK  $msg") Green
  Row
  Row ("Origen       $origin")
  Row ("Proyecto     $project")
  Row
  Rule $ML $MR
  Row
  Row "PRIMEROS PASOS" Cyan
  Row
  Row "01  Define el objetivo que quieres alcanzar."
  Row "02  Describe la tarea y aporta el contexto necesario."
  Row "03  Revisa las propuestas y valida los resultados."
  Row
  Rule $ML $MR
  Row ("Repositorio  github.com/$Repo") DarkCyan
  Rule $BL $BR
  Write-Host ""
}
finally {
  if (Test-Path $Tmp) { Remove-Item $Tmp -Recurse -Force -ErrorAction SilentlyContinue }
}
