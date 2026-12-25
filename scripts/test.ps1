# NEXUS Unified Test & Check Runner
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$venvPy = Join-Path $root 'services\api\.venv\Scripts\python.exe'
if (-not (Test-Path $venvPy)) {
    throw "Python venv not found. Run scripts/setup.ps1 first."
}

Write-Host "=== Backend Ruff Check ===" -ForegroundColor Cyan
& $venvPy -m ruff check --config services/api/pyproject.toml services/api/src tests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "=== Backend Pytest ===" -ForegroundColor Cyan
& $venvPy -m pytest -c services/api/pyproject.toml -v
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "=== Frontend Typecheck ===" -ForegroundColor Cyan
npm run typecheck:desktop
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "=== Frontend Build ===" -ForegroundColor Cyan
npm run build:desktop
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "All checks passed." -ForegroundColor Green
