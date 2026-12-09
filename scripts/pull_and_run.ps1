<#
.SYNOPSIS
    Pulls the latest changes from origin/main and launches RockyFotesenCrateDigger.py.
#>
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location -Path $repoRoot

Write-Host "Pulling latest changes from origin/main..." -ForegroundColor Cyan
git pull --ff-only origin main

$appScript = Join-Path $repoRoot "RockyFotesenCrateDigger.py"
if (-not (Test-Path -LiteralPath $appScript)) {
    throw "Could not find RockyFotesenCrateDigger.py at: $appScript"
}

Write-Host "Starting RockyFotesenCrateDigger.py..." -ForegroundColor Green
python $appScript
