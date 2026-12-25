# NEXUS Local Dev Runner (FastAPI backend + Vite desktop UI)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$venvPy = Join-Path $root 'services\api\.venv\Scripts\python.exe'
if (-not (Test-Path $venvPy)) {
    throw "Python venv not found. Run scripts/setup.ps1 first."
}

$env:NEXUS_API_HOST = '127.0.0.1'
$env:NEXUS_API_PORT = '8765'

Write-Host "Starting NEXUS API on http://127.0.0.1:8765 ..." -ForegroundColor Cyan
$apiProc = Start-Process -FilePath $venvPy -ArgumentList '-m', 'uvicorn', 'nexus_api.main:app', '--host', '127.0.0.1', '--port', '8765', '--reload' -WorkingDirectory (Join-Path $root 'services\api') -PassThru

try {
    Write-Host "Starting NEXUS Desktop UI (Vite) ..." -ForegroundColor Cyan
    npm run dev:desktop
} finally {
    if ($apiProc -and -not $apiProc.HasExited) {
        Stop-Process -Id $apiProc.Id -Force
    }
}
