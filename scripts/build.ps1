# NEXUS Build Script
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

npm run typecheck:desktop
npm run build:desktop

if ((Get-Command cargo -ErrorAction SilentlyContinue) -and (Get-Command rustc -ErrorAction SilentlyContinue)) {
    Write-Host "Rust detected — building Tauri desktop bundle..." -ForegroundColor Cyan
    npm --workspace=apps/desktop run tauri build
} else {
    Write-Host "Rust/Cargo not installed — frontend bundle built in apps/desktop/dist. Install Rust + MSVC Build Tools to compile the Tauri Windows installer." -ForegroundColor Yellow
}
