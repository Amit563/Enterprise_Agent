[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "Virtual environment is missing at $python." }
Push-Location (Join-Path $root "backend")
try { & $python -m app.db.cli validate; exit $LASTEXITCODE }
finally { Pop-Location }