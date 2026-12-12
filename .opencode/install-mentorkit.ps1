# MentorKit — native PowerShell installer (Windows).
$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Helper = Join-Path $ScriptDir "mentorkit.py"
if (-not (Test-Path $Helper)) { throw "Falta .opencode/mentorkit.py" }

function Resolve-Uv {
  $command = Get-Command uv -ErrorAction SilentlyContinue
  if ($command) { return $command.Source }
  $candidates = @(
    (Join-Path $HOME ".local\bin\uv.exe"),
    (Join-Path $HOME ".cargo\bin\uv.exe"),
    (Join-Path $env:LOCALAPPDATA "Programs\uv\uv.exe")
  )
  foreach ($candidate in $candidates) {
    if ($candidate -and (Test-Path $candidate)) { return $candidate }
  }
  return $null
}

$uvPath = Resolve-Uv
if (-not $uvPath) {
  Write-Host "uv no encontrado; instalando desde el instalador oficial..."
  $env:UV_NO_MODIFY_PATH = "1"
  Invoke-Expression (Invoke-RestMethod https://astral.sh/uv/install.ps1)
  $uvPath = Resolve-Uv
}
if (-not $uvPath) {
  throw "No se pudo obtener uv. Instálalo desde https://docs.astral.sh/uv/"
}

& $uvPath run --python 3.12 $Helper fix
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
