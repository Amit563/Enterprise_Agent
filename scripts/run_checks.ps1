$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) { Write-Error "Virtual environment is missing." }

Push-Location (Join-Path $root "backend")
try {
    & $python -m pip check
    & $python -m ruff check app tests
    & $python -m pytest
}
finally { Pop-Location }

Push-Location (Join-Path $root "frontend")
try {
    npm run lint
    npm run typecheck
    npm run test
    npm run build
}
finally { Pop-Location }