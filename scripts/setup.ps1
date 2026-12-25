# NEXUS Idempotent Setup Script
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "Running NEXUS setup from $root" -ForegroundColor Cyan

# 1. Python API virtualenv
$venvPath = Join-Path $root 'services\api\.venv'
if (-not (Test-Path $venvPath)) {
    Write-Host "Creating Python virtual environment at $venvPath..." -ForegroundColor Cyan
    python -m venv $venvPath
}
$venvPy = Join-Path $venvPath 'Scripts\python.exe'
& $venvPy -m pip install --upgrade pip
& $venvPy -m pip install -e "services/api[dev]"

# 2. Frontend npm workspace dependencies
Write-Host "Installing npm workspace dependencies..." -ForegroundColor Cyan
npm install

Write-Host "Setup complete." -ForegroundColor Green
