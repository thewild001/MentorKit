# Native PowerShell verification launcher.
param([switch]$Json)
$ErrorActionPreference = "Stop"
$helper = Join-Path $PSScriptRoot "mentorkit.py"
if (-not (Test-Path $helper)) { throw "Falta mentorkit.py" }

$uv = Get-Command uv -ErrorAction SilentlyContinue
$uvPath = if ($uv) { $uv.Source } else { $null }
if (-not $uvPath) {
  $candidates = @(
    (Join-Path $HOME ".local\bin\uv.exe"),
    (Join-Path $HOME ".cargo\bin\uv.exe"),
    (Join-Path $env:LOCALAPPDATA "Programs\uv\uv.exe")
  )
  foreach ($candidate in $candidates) {
    if ($candidate -and (Test-Path $candidate)) { $uvPath = $candidate; break }
  }
}
if (-not $uvPath) { throw "uv no disponible. Ejecuta install-mentorkit.ps1." }

if ($Json) { & $uvPath run --python 3.12 $helper verify --json }
else { & $uvPath run --python 3.12 $helper verify }
exit $LASTEXITCODE
