[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Backup,
    [Parameter(Mandatory = $true)][string]$Destination,
    [switch]$Overwrite
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "Virtual environment is missing at $python." }
Push-Location (Join-Path $root "backend")
try {
    $arguments = @("-m", "app.db.cli", "restore", $Backup, $Destination)
    if ($Overwrite) { $arguments += "--overwrite" }
    & $python @arguments
    exit $LASTEXITCODE
}
finally { Pop-Location }