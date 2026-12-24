$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$storage = Join-Path $root ".playwright\storage"
New-Item -ItemType Directory -Force -Path $storage | Out-Null
$databasePath = Join-Path $storage "database\e2e.db"
Remove-Item -LiteralPath $databasePath -Force -ErrorAction SilentlyContinue
$env:STORAGE_ROOT = $storage
$env:DATABASE_URL = "sqlite:///" + ($databasePath -replace "\\", "/")
$env:APP_ENV = "test"
$env:AUTH_ENABLED = "true"
$secretBytes = [byte[]]::new(48)
$random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
try {
  $random.GetBytes($secretBytes)
} finally {
  $random.Dispose()
}
$env:AUTH_JWT_SECRET = [Convert]::ToBase64String($secretBytes)
$env:AUTH_COOKIE_SECURE = "false"
$env:CORS_ORIGINS = '["http://127.0.0.1:5174"]'
$env:LLM_ENABLED = "true"
$env:LLM_PROVIDER = "mock"
$python = Join-Path $root ".venv\Scripts\python.exe"
Push-Location (Join-Path $root "backend")
try {
  & $python -m alembic upgrade head
  & $python -m app.e2e_bootstrap
  & $python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
} finally {
  Pop-Location
}