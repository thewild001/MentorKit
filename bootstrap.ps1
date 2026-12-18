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

  # Explicit product allowlists: do not deploy repository maintenance material.
  function Copy-MentorKitPayload([string]$Source,[string]$Destination) {
    $files = @(
      "README.md","constitution.template.md",
      "odd/CONTRACT.md","odd/README.md","odd/PERSISTENCE.md",
      "odd/knowledge/CONTRACT.md","odd/knowledge/README.md",
      "odd/planning/CONTRACT.md","odd/planning/README.md",
      "odd/planning/templates/implementation-plan.md",
      "odd/tasks/README.md","odd/templates/task.md",
      "capabilities/catalog/README.md",
      "capabilities/runtime/CONTRACT.md","capabilities/runtime/README.md",
      "capabilities/runtime/AUTHORIZATION-THREAT-MODEL.md"
    )
    $directories = @("skills","capabilities/runtime/capabilities")
    New-Item -ItemType Directory -Path $Destination -Force | Out-Null
    foreach ($relative in $files) {
      $sourceFile = Join-Path $Source $relative
      if (-not (Test-Path -LiteralPath $sourceFile -PathType Leaf)) { continue }
      $target = Join-Path $Destination $relative
      New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
      Copy-Item -LiteralPath $sourceFile -Destination $target -Force
    }
    foreach ($relative in $directories) {
      Copy-TreeManaged (Join-Path $Source $relative) (Join-Path $Destination $relative)
    }
  }
  function Copy-OpenCodeSkills([string]$Source,[string]$Destination) {
    if (-not (Test-Path -LiteralPath $Source -PathType Container)) { return }
    $sourceRoot = [IO.Path]::GetFullPath($Source).TrimEnd([char[]]@([IO.Path]::DirectorySeparatorChar,[IO.Path]::AltDirectorySeparatorChar)) + [IO.Path]::DirectorySeparatorChar
    Get-ChildItem -LiteralPath $Source -File -Recurse -Force | ForEach-Object {
      $relative = $_.FullName.Substring($sourceRoot.Length)
      if ($relative -match '(^|/)(CREATION-LOG\.md|test-academic\.md|test-pressure-[^/]*\.md|find-polluter\.sh)    $files = @(
      "README.md","mentorkit.py","mentorkit_splash.py","capabilities_mcp.py",
      "prd_extract.py","requirements.lock","install-mentorkit.sh",
      "install-mentorkit.ps1","install-mentorkit.cmd",
      "mentorkit-verify.sh","mentorkit-verify.ps1","mentorkit-verify.cmd",
      "mentorkit-odd-task.sh","mentorkit-odd-task.ps1","mentorkit-odd-task.cmd",
      "mentorkit-python.sh"
    )
    New-Item -ItemType Directory -Path $Destination -Force | Out-Null
    foreach ($relative in $files) {
      $sourceFile = Join-Path $Source $relative
      if (Test-Path -LiteralPath $sourceFile -PathType Leaf) {
        Copy-Item -LiteralPath $sourceFile -Destination (Join-Path $Destination $relative) -Force
      }
    }
    Copy-OpenCodeSkills (Join-Path $Source "skills") (Join-Path $Destination "skills")
    Copy-TreeManaged (Join-Path $Source "agents") (Join-Path $Destination "agents")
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
    Copy-MentorKitPayload (Join-Path $root.FullName ".mentorkit") $homeKit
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
      foreach ($managedFile in @("mentorkit.py","mentorkit_splash.py","capabilities_mcp.py","prd_extract.py","requirements.in","requirements.lock","install-mentorkit.ps1","install-mentorkit.sh","mentorkit-verify.ps1","mentorkit-verify.sh")) {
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
    if (Test-Path $shared) { Copy-MentorKitPayload $shared ".mentorkit" }
    $agents=Join-Path $root.FullName "AGENTS.md"; if (Test-Path $agents) { Copy-Item $agents "." -Force }
    if ($selected -contains "claude") { foreach ($f in @("CLAUDE.md",".claude")) { $src=Join-Path $root.FullName $f; if (Test-Path $src) { Copy-Item $src "." -Recurse -Force } } }
    if ($selected -contains "opencode") { Copy-OpenCodePayload (Join-Path $root.FullName ".opencode") ".opencode" }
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
  # Premium success splash: mirrors the Bash experience and remains PS 5.1-compatible.
  function Show-PremiumSuccessSplash {
    $width = 66
    $columns = 80
    try { if ($Host.UI.RawUI.WindowSize.Width -gt 0) { $columns = $Host.UI.RawUI.WindowSize.Width } } catch { }
    $framed = $columns -ge 70
    if (-not $framed) { $width = [Math]::Max(30, [Math]::Min(66, $columns - 4)) }

    $utf8 = $false
    try { $utf8 = ([Console]::OutputEncoding.CodePage -eq 65001) } catch { }
    $noColor = -not [string]::IsNullOrEmpty($env:NO_COLOR) -or [Console]::IsOutputRedirected -or $env:TERM -eq "dumb"
    $ansi = -not $noColor -and (
      $PSVersionTable.PSVersion.Major -ge 7 -or
      -not [string]::IsNullOrEmpty($env:WT_SESSION) -or
      -not [string]::IsNullOrEmpty($env:ANSICON) -or
      $env:ConEmuANSI -eq "ON"
    )

    if ($utf8) {
      $horizontal = [string][char]0x2500; $vertical = [string][char]0x2502
      $topLeft = [string][char]0x256D; $topRight = [string][char]0x256E
      $bottomLeft = [string][char]0x2570; $bottomRight = [string][char]0x256F
      $middleLeft = [string][char]0x251C; $middleRight = [string][char]0x2524
      $check = [string][char]0x2713
      $tagline = "ODD  " + [string][char]0xB7 + "  INGENIERIA DE SOFTWARE AGENTICA"
    } else {
      $horizontal = "-"; $vertical = "|"
      $topLeft = "+"; $topRight = "+"; $bottomLeft = "+"; $bottomRight = "+"
      $middleLeft = "+"; $middleRight = "+"
      $check = "OK"
      $tagline = "ODD  |  INGENIERIA DE SOFTWARE AGENTICA"
    }

    $frameColor = "DarkCyan"; $labelColor = "Gray"; $accentColor = "Cyan"; $successColor = "Green"
    $reset = ""; $frameAnsi = ""; $labelAnsi = ""; $accentAnsi = ""; $purpleAnsi = ""; $successAnsi = ""
    if ($ansi) {
      $reset = [char]27 + "[0m"
      $frameAnsi = [char]27 + "[38;2;30;64;96m"
      $labelAnsi = [char]27 + "[38;2;203;213;225m"
      $accentAnsi = [char]27 + "[38;2;56;189;248m"
      $purpleAnsi = [char]27 + "[38;2;139;92;246m"
      $successAnsi = [char]27 + "[38;2;134;239;172m"
    }

    function Fit-SplashText([string]$Text, [int]$Maximum) {
      if ($Text.Length -le $Maximum) { return $Text }
      if ($Maximum -le 3) { return $Text.Substring(0, [Math]::Max(0, $Maximum)) }
      return "..." + $Text.Substring($Text.Length - ($Maximum - 3))
    }
    function Write-SplashPart([string]$Text, [string]$Ansi, [string]$ConsoleColor) {
      if ($script:__MentorKitSplashAnsi) {
        Write-Host ($Ansi + $Text + $script:__MentorKitSplashReset) -NoNewline
      } elseif ($script:__MentorKitSplashColor) {
        Write-Host $Text -NoNewline -ForegroundColor $ConsoleColor
      } else {
        Write-Host $Text -NoNewline
      }
    }
    function Write-SplashRow([string]$Text = "", [string]$Ansi = "", [string]$ConsoleColor = "Gray", [switch]$Center) {
      $textLimit = if ($script:__MentorKitSplashFramed) { $script:__MentorKitSplashWidth - 2 } else { $script:__MentorKitSplashWidth }
      $Text = Fit-SplashText $Text $textLimit
      if ($Center) { $left = [int][Math]::Floor(($script:__MentorKitSplashWidth - $Text.Length) / 2) } else { $left = 3 }
      if ($left -gt $script:__MentorKitSplashWidth - $Text.Length) { $left = 0 }
      $right = [Math]::Max(0, $script:__MentorKitSplashWidth - $left - $Text.Length)
      if ($script:__MentorKitSplashFramed) { Write-SplashPart ("  " + $script:__MentorKitSplashVertical) $script:__MentorKitSplashFrameAnsi "DarkGray" }
      Write-SplashPart ((" " * $left) + $Text + (" " * $right)) $Ansi $ConsoleColor
      if ($script:__MentorKitSplashFramed) { Write-SplashPart $script:__MentorKitSplashVertical $script:__MentorKitSplashFrameAnsi "DarkGray" }
      Write-Host ""
    }
    function Write-SplashRule([string]$Left, [string]$Right) {
      if ($script:__MentorKitSplashFramed) {
        Write-SplashPart ("  " + $Left + ($script:__MentorKitSplashHorizontal * $script:__MentorKitSplashWidth) + $Right) $script:__MentorKitSplashFrameAnsi "DarkGray"
        Write-Host ""
      } else { Write-Host "" }
    }

    $script:__MentorKitSplashAnsi = $ansi
    $script:__MentorKitSplashColor = -not $noColor
    $script:__MentorKitSplashReset = $reset
    $script:__MentorKitSplashFrameAnsi = $frameAnsi
    $script:__MentorKitSplashWidth = $width
    $script:__MentorKitSplashFramed = $framed
    $script:__MentorKitSplashVertical = $vertical
    $script:__MentorKitSplashHorizontal = $horizontal

    $art = @(
      " __  __            _             _  ___ _",
      "|  \/  | ___ _ __ | |_ ___  _ __| |/ (_) |_",
      "| |\/| |/ _ \ '_ \| __/ _ \| '__| ' /| | __|",
      "| |  | |  __/ | | | || (_) | |  | . \| | |_",
      "|_|  |_|\___|_| |_|\__\___/|_|  |_|\_\_|\__|"
    )
    $artWidth = ($art | ForEach-Object { $_.Length } | Measure-Object -Maximum).Maximum
    $project = Fit-SplashText (Get-Location).Path ($width - 22)
    $origin = Fit-SplashText "$Repo @ $Branch" ($width - 22)
    $url = "github.com/$Repo"

    Write-Host ""
    Write-SplashRule $topLeft $topRight
    Write-SplashRow
    if ($utf8) {
      $networkTop = "   " + [string][char]0x25C7 + ([string][char]0x2500 * 4) + [string][char]0x25CF + ([string][char]0x2500 * 4) + [string][char]0x25C7 + "       " + [string][char]0x25C7 + ([string][char]0x2500 * 4) + [string][char]0x25CF + ([string][char]0x2500 * 4) + [string][char]0x25C7
      $networkMid = "       " + [string][char]0x2572 + "   " + [string][char]0x2571 + "           " + [string][char]0x2572 + "   " + [string][char]0x2571
      $networkBottom = "        " + [string][char]0x25CF + ([string][char]0x2500 * 15) + [string][char]0x25CF
    } else {
      $networkTop = "   o----+----o       o----+----o"
      $networkMid = "       \\   /           \\   /"
      $networkBottom = "        +---------------+"
    }
    Write-SplashRow $networkTop $accentAnsi "Cyan" -Center
    Write-SplashRow $networkMid $purpleAnsi "Magenta" -Center
    Write-SplashRow $networkBottom $accentAnsi "Cyan" -Center
    Write-SplashRow
    if ($framed -and $width -ge ($artWidth + 4)) {
      foreach ($line in $art) { Write-SplashRow $line $accentAnsi "Yellow" -Center }
    } else {
      Write-SplashRow "MENTORKIT" $accentAnsi "Yellow"
    }
    Write-SplashRow
    Write-SplashRow $tagline $labelAnsi "Gray" -Center
    Write-SplashRule $middleLeft $middleRight
    Write-SplashRow
    Write-SplashRow "$check  Instalacion completada" $successAnsi "Green"
    Write-SplashRow
    Write-SplashRow ("Origen       " + $origin) $labelAnsi "Gray"
    Write-SplashRow ("Proyecto     " + $project) $labelAnsi "Gray"
    Write-SplashRule $middleLeft $middleRight
    Write-SplashRow
    Write-SplashRow "TU FLUJO ODD" $accentAnsi "Yellow"
    Write-SplashRow
    Write-SplashRow "01  Autoriza y explora el cambio antes de actuar."
    Write-SplashRow "02  Planifica e implementa con el proceso adecuado."
    Write-SplashRow "03  Verifica la evidencia y cierra la entrega."
    Write-SplashRule $middleLeft $middleRight
    Write-SplashRow ("Repositorio  " + $url) $accentAnsi "Yellow"
    Write-SplashRule $bottomLeft $bottomRight
    Write-Host ""

    Remove-Variable __MentorKitSplashAnsi,__MentorKitSplashColor,__MentorKitSplashReset,__MentorKitSplashFrameAnsi,__MentorKitSplashWidth,__MentorKitSplashFramed,__MentorKitSplashVertical,__MentorKitSplashHorizontal -Scope Script -ErrorAction SilentlyContinue
  }
  # Keep the complete terminal summary even when the graphical window
  # is available; the GUI complements the console output.
  Show-PremiumSuccessSplash
  if ($env:MENTORKIT_SPLASH_MODE -ne "terminal") {
    # The welcome screen belongs to the installer, not to a specific adapter.
    $splashScript = Join-Path $root.FullName ".opencode/mentorkit_splash.py"
    $pythonCandidates = @()
    foreach ($candidateName in @("python", "py")) {
      $candidateCommand = Get-Command $candidateName -ErrorAction SilentlyContinue
      if ($candidateCommand) {
        $prefix = if ($candidateName -eq "py") { @("-3") } else { @() }
        $pythonCandidates += ,@($candidateCommand.Source, $prefix)
      }
    }
    $runtimeRoot = if ($scope -eq "global") { Join-Path $HOME ".mentorkit" } else { Join-Path (Get-Location) ".mentorkit" }
    $venvPython = Join-Path $runtimeRoot "venv/Scripts/python.exe"
    if (Test-Path $venvPython) { $pythonCandidates += ,@($venvPython, @()) }

    if (Test-Path $splashScript) {
      foreach ($candidate in $pythonCandidates) {
        $pythonExe = $candidate[0]
        $pythonPrefix = @($candidate[1])
        try {
          & $pythonExe @pythonPrefix -c "import tkinter" *> $null
          if ($LASTEXITCODE -eq 0) {
            & $pythonExe @pythonPrefix $splashScript --repo $Repo --branch $Branch --project (Get-Location).Path --contexts ($selected -join ", ") --version "v1.0.0"
            if ($LASTEXITCODE -eq 0) { break }
          }
        } catch { continue }
      }
    }
  }
  # A missing Tk/display is an optional presentation fallback, never an
  # installation failure. Do not leak the failed optional Python exit code.
  $global:LASTEXITCODE = 0
}
finally {
  if (Test-Path $Tmp) { Remove-Item $Tmp -Recurse -Force -ErrorAction SilentlyContinue }
}
) { return }
      $target = Join-Path $Destination $relative
      New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
      Copy-Item -LiteralPath $_.FullName -Destination $target -Force
    }
  }
  function Copy-OpenCodePayload([string]$Source,[string]$Destination) {
    $files = @(
      "README.md","mentorkit.py","mentorkit_splash.py","capabilities_mcp.py",
      "prd_extract.py","requirements.lock","install-mentorkit.sh",
      "install-mentorkit.ps1","install-mentorkit.cmd",
      "mentorkit-verify.sh","mentorkit-verify.ps1","mentorkit-verify.cmd",
      "mentorkit-odd-task.sh","mentorkit-odd-task.ps1","mentorkit-odd-task.cmd",
      "mentorkit-python.sh"
    )
    New-Item -ItemType Directory -Path $Destination -Force | Out-Null
    foreach ($relative in $files) {
      $sourceFile = Join-Path $Source $relative
      if (Test-Path -LiteralPath $sourceFile -PathType Leaf) {
        Copy-Item -LiteralPath $sourceFile -Destination (Join-Path $Destination $relative) -Force
      }
    }
    foreach ($relative in @("skills","agents")) {
      Copy-TreeManaged (Join-Path $Source $relative) (Join-Path $Destination $relative)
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
    Copy-MentorKitPayload (Join-Path $root.FullName ".mentorkit") $homeKit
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
      foreach ($managedFile in @("mentorkit.py","mentorkit_splash.py","capabilities_mcp.py","prd_extract.py","requirements.in","requirements.lock","install-mentorkit.ps1","install-mentorkit.sh","mentorkit-verify.ps1","mentorkit-verify.sh")) {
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
    if (Test-Path $shared) { Copy-MentorKitPayload $shared ".mentorkit" }
    $agents=Join-Path $root.FullName "AGENTS.md"; if (Test-Path $agents) { Copy-Item $agents "." -Force }
    if ($selected -contains "claude") { foreach ($f in @("CLAUDE.md",".claude")) { $src=Join-Path $root.FullName $f; if (Test-Path $src) { Copy-Item $src "." -Recurse -Force } } }
    if ($selected -contains "opencode") { Copy-OpenCodePayload (Join-Path $root.FullName ".opencode") ".opencode" }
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
  # Premium success splash: mirrors the Bash experience and remains PS 5.1-compatible.
  function Show-PremiumSuccessSplash {
    $width = 66
    $columns = 80
    try { if ($Host.UI.RawUI.WindowSize.Width -gt 0) { $columns = $Host.UI.RawUI.WindowSize.Width } } catch { }
    $framed = $columns -ge 70
    if (-not $framed) { $width = [Math]::Max(30, [Math]::Min(66, $columns - 4)) }

    $utf8 = $false
    try { $utf8 = ([Console]::OutputEncoding.CodePage -eq 65001) } catch { }
    $noColor = -not [string]::IsNullOrEmpty($env:NO_COLOR) -or [Console]::IsOutputRedirected -or $env:TERM -eq "dumb"
    $ansi = -not $noColor -and (
      $PSVersionTable.PSVersion.Major -ge 7 -or
      -not [string]::IsNullOrEmpty($env:WT_SESSION) -or
      -not [string]::IsNullOrEmpty($env:ANSICON) -or
      $env:ConEmuANSI -eq "ON"
    )

    if ($utf8) {
      $horizontal = [string][char]0x2500; $vertical = [string][char]0x2502
      $topLeft = [string][char]0x256D; $topRight = [string][char]0x256E
      $bottomLeft = [string][char]0x2570; $bottomRight = [string][char]0x256F
      $middleLeft = [string][char]0x251C; $middleRight = [string][char]0x2524
      $check = [string][char]0x2713
      $tagline = "ODD  " + [string][char]0xB7 + "  INGENIERIA DE SOFTWARE AGENTICA"
    } else {
      $horizontal = "-"; $vertical = "|"
      $topLeft = "+"; $topRight = "+"; $bottomLeft = "+"; $bottomRight = "+"
      $middleLeft = "+"; $middleRight = "+"
      $check = "OK"
      $tagline = "ODD  |  INGENIERIA DE SOFTWARE AGENTICA"
    }

    $frameColor = "DarkCyan"; $labelColor = "Gray"; $accentColor = "Cyan"; $successColor = "Green"
    $reset = ""; $frameAnsi = ""; $labelAnsi = ""; $accentAnsi = ""; $purpleAnsi = ""; $successAnsi = ""
    if ($ansi) {
      $reset = [char]27 + "[0m"
      $frameAnsi = [char]27 + "[38;2;30;64;96m"
      $labelAnsi = [char]27 + "[38;2;203;213;225m"
      $accentAnsi = [char]27 + "[38;2;56;189;248m"
      $purpleAnsi = [char]27 + "[38;2;139;92;246m"
      $successAnsi = [char]27 + "[38;2;134;239;172m"
    }

    function Fit-SplashText([string]$Text, [int]$Maximum) {
      if ($Text.Length -le $Maximum) { return $Text }
      if ($Maximum -le 3) { return $Text.Substring(0, [Math]::Max(0, $Maximum)) }
      return "..." + $Text.Substring($Text.Length - ($Maximum - 3))
    }
    function Write-SplashPart([string]$Text, [string]$Ansi, [string]$ConsoleColor) {
      if ($script:__MentorKitSplashAnsi) {
        Write-Host ($Ansi + $Text + $script:__MentorKitSplashReset) -NoNewline
      } elseif ($script:__MentorKitSplashColor) {
        Write-Host $Text -NoNewline -ForegroundColor $ConsoleColor
      } else {
        Write-Host $Text -NoNewline
      }
    }
    function Write-SplashRow([string]$Text = "", [string]$Ansi = "", [string]$ConsoleColor = "Gray", [switch]$Center) {
      $textLimit = if ($script:__MentorKitSplashFramed) { $script:__MentorKitSplashWidth - 2 } else { $script:__MentorKitSplashWidth }
      $Text = Fit-SplashText $Text $textLimit
      if ($Center) { $left = [int][Math]::Floor(($script:__MentorKitSplashWidth - $Text.Length) / 2) } else { $left = 3 }
      if ($left -gt $script:__MentorKitSplashWidth - $Text.Length) { $left = 0 }
      $right = [Math]::Max(0, $script:__MentorKitSplashWidth - $left - $Text.Length)
      if ($script:__MentorKitSplashFramed) { Write-SplashPart ("  " + $script:__MentorKitSplashVertical) $script:__MentorKitSplashFrameAnsi "DarkGray" }
      Write-SplashPart ((" " * $left) + $Text + (" " * $right)) $Ansi $ConsoleColor
      if ($script:__MentorKitSplashFramed) { Write-SplashPart $script:__MentorKitSplashVertical $script:__MentorKitSplashFrameAnsi "DarkGray" }
      Write-Host ""
    }
    function Write-SplashRule([string]$Left, [string]$Right) {
      if ($script:__MentorKitSplashFramed) {
        Write-SplashPart ("  " + $Left + ($script:__MentorKitSplashHorizontal * $script:__MentorKitSplashWidth) + $Right) $script:__MentorKitSplashFrameAnsi "DarkGray"
        Write-Host ""
      } else { Write-Host "" }
    }

    $script:__MentorKitSplashAnsi = $ansi
    $script:__MentorKitSplashColor = -not $noColor
    $script:__MentorKitSplashReset = $reset
    $script:__MentorKitSplashFrameAnsi = $frameAnsi
    $script:__MentorKitSplashWidth = $width
    $script:__MentorKitSplashFramed = $framed
    $script:__MentorKitSplashVertical = $vertical
    $script:__MentorKitSplashHorizontal = $horizontal

    $art = @(
      " __  __            _             _  ___ _",
      "|  \/  | ___ _ __ | |_ ___  _ __| |/ (_) |_",
      "| |\/| |/ _ \ '_ \| __/ _ \| '__| ' /| | __|",
      "| |  | |  __/ | | | || (_) | |  | . \| | |_",
      "|_|  |_|\___|_| |_|\__\___/|_|  |_|\_\_|\__|"
    )
    $artWidth = ($art | ForEach-Object { $_.Length } | Measure-Object -Maximum).Maximum
    $project = Fit-SplashText (Get-Location).Path ($width - 22)
    $origin = Fit-SplashText "$Repo @ $Branch" ($width - 22)
    $url = "github.com/$Repo"

    Write-Host ""
    Write-SplashRule $topLeft $topRight
    Write-SplashRow
    if ($utf8) {
      $networkTop = "   " + [string][char]0x25C7 + ([string][char]0x2500 * 4) + [string][char]0x25CF + ([string][char]0x2500 * 4) + [string][char]0x25C7 + "       " + [string][char]0x25C7 + ([string][char]0x2500 * 4) + [string][char]0x25CF + ([string][char]0x2500 * 4) + [string][char]0x25C7
      $networkMid = "       " + [string][char]0x2572 + "   " + [string][char]0x2571 + "           " + [string][char]0x2572 + "   " + [string][char]0x2571
      $networkBottom = "        " + [string][char]0x25CF + ([string][char]0x2500 * 15) + [string][char]0x25CF
    } else {
      $networkTop = "   o----+----o       o----+----o"
      $networkMid = "       \\   /           \\   /"
      $networkBottom = "        +---------------+"
    }
    Write-SplashRow $networkTop $accentAnsi "Cyan" -Center
    Write-SplashRow $networkMid $purpleAnsi "Magenta" -Center
    Write-SplashRow $networkBottom $accentAnsi "Cyan" -Center
    Write-SplashRow
    if ($framed -and $width -ge ($artWidth + 4)) {
      foreach ($line in $art) { Write-SplashRow $line $accentAnsi "Yellow" -Center }
    } else {
      Write-SplashRow "MENTORKIT" $accentAnsi "Yellow"
    }
    Write-SplashRow
    Write-SplashRow $tagline $labelAnsi "Gray" -Center
    Write-SplashRule $middleLeft $middleRight
    Write-SplashRow
    Write-SplashRow "$check  Instalacion completada" $successAnsi "Green"
    Write-SplashRow
    Write-SplashRow ("Origen       " + $origin) $labelAnsi "Gray"
    Write-SplashRow ("Proyecto     " + $project) $labelAnsi "Gray"
    Write-SplashRule $middleLeft $middleRight
    Write-SplashRow
    Write-SplashRow "TU FLUJO ODD" $accentAnsi "Yellow"
    Write-SplashRow
    Write-SplashRow "01  Autoriza y explora el cambio antes de actuar."
    Write-SplashRow "02  Planifica e implementa con el proceso adecuado."
    Write-SplashRow "03  Verifica la evidencia y cierra la entrega."
    Write-SplashRule $middleLeft $middleRight
    Write-SplashRow ("Repositorio  " + $url) $accentAnsi "Yellow"
    Write-SplashRule $bottomLeft $bottomRight
    Write-Host ""

    Remove-Variable __MentorKitSplashAnsi,__MentorKitSplashColor,__MentorKitSplashReset,__MentorKitSplashFrameAnsi,__MentorKitSplashWidth,__MentorKitSplashFramed,__MentorKitSplashVertical,__MentorKitSplashHorizontal -Scope Script -ErrorAction SilentlyContinue
  }
  # Keep the complete terminal summary even when the graphical window
  # is available; the GUI complements the console output.
  Show-PremiumSuccessSplash
  if ($env:MENTORKIT_SPLASH_MODE -ne "terminal") {
    # The welcome screen belongs to the installer, not to a specific adapter.
    $splashScript = Join-Path $root.FullName ".opencode/mentorkit_splash.py"
    $pythonCandidates = @()
    foreach ($candidateName in @("python", "py")) {
      $candidateCommand = Get-Command $candidateName -ErrorAction SilentlyContinue
      if ($candidateCommand) {
        $prefix = if ($candidateName -eq "py") { @("-3") } else { @() }
        $pythonCandidates += ,@($candidateCommand.Source, $prefix)
      }
    }
    $runtimeRoot = if ($scope -eq "global") { Join-Path $HOME ".mentorkit" } else { Join-Path (Get-Location) ".mentorkit" }
    $venvPython = Join-Path $runtimeRoot "venv/Scripts/python.exe"
    if (Test-Path $venvPython) { $pythonCandidates += ,@($venvPython, @()) }

    if (Test-Path $splashScript) {
      foreach ($candidate in $pythonCandidates) {
        $pythonExe = $candidate[0]
        $pythonPrefix = @($candidate[1])
        try {
          & $pythonExe @pythonPrefix -c "import tkinter" *> $null
          if ($LASTEXITCODE -eq 0) {
            & $pythonExe @pythonPrefix $splashScript --repo $Repo --branch $Branch --project (Get-Location).Path --contexts ($selected -join ", ") --version "v1.0.0"
            if ($LASTEXITCODE -eq 0) { break }
          }
        } catch { continue }
      }
    }
  }
  # A missing Tk/display is an optional presentation fallback, never an
  # installation failure. Do not leak the failed optional Python exit code.
  $global:LASTEXITCODE = 0
}
finally {
  if (Test-Path $Tmp) { Remove-Item $Tmp -Recurse -Force -ErrorAction SilentlyContinue }
}
