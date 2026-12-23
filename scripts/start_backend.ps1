[CmdletBinding()]
param(
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    Write-Error "Virtual environment was not found at $python. Create or restore .venv before starting the backend."
}

& $python -c "import fastapi, uvicorn, pydantic_settings" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Phase 2 backend dependencies are missing. Run: .\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt"
}

if (Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue) {
    Write-Error "Port $Port is already in use. Choose another local port with -Port and set API_PORT accordingly."
}

Push-Location (Join-Path $root "backend")
try {
    & $python -m uvicorn app.main:app --host 127.0.0.1 --port $Port
}
finally {
    Pop-Location
}