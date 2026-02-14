$ErrorActionPreference = "Stop"

$utf8 = New-Object System.Text.UTF8Encoding $false
[Console]::OutputEncoding = $utf8
[Console]::InputEncoding = $utf8
$OutputEncoding = $utf8
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

$projectRoot = $PSScriptRoot

# Use a project-local venv only (one-project-one-venv).
$py = Join-Path $projectRoot ".venv\\Scripts\\python.exe"

if (-not (Test-Path $py)) {
  throw "Python venv not found. Create it under $projectRoot\\.venv (recommended)."
}

Push-Location $projectRoot
try {
  & $py -m speech_ptt @args
} finally {
  Pop-Location
}
