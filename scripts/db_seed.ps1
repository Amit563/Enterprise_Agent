[CmdletBinding()]
param([switch]$Generate, [switch]$OverwriteDatasets)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "Virtual environment is missing at $python." }
Push-Location (Join-Path $root "backend")
try {
    if ($Generate) {
        $arguments = @("-m", "app.db.cli", "generate-datasets")
        if ($OverwriteDatasets) { $arguments += "--overwrite" }
        & $python @arguments
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    & $python -m app.db.cli seed
    exit $LASTEXITCODE
}
finally { Pop-Location }