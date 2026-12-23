[CmdletBinding()]
param(
    [int]$Port = 5173
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$frontend = Join-Path $root "frontend"

if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Write-Error "npm is not available. Install a supported Node.js release before starting the frontend."
}
if (-not (Test-Path (Join-Path $frontend "node_modules"))) {
    Write-Error "Frontend dependencies are missing. Run npm install from the frontend directory."
}
if (Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue) {
    Write-Error "Port $Port is already in use. Choose another local port with -Port and update the Vite configuration/environment."
}

Push-Location $frontend
try {
    npm run dev -- --port $Port
}
finally {
    Pop-Location
}