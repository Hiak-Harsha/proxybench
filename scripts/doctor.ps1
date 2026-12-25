# NEXUS Environment Doctor
$ErrorActionPreference = 'Continue'
Write-Host "=== NEXUS Environment Check ===" -ForegroundColor Cyan

$checks = @(
    @{ Name = 'git'; Cmd = 'git'; Args = '--version'; Required = $true },
    @{ Name = 'node'; Cmd = 'node'; Args = '--version'; Required = $true },
    @{ Name = 'npm'; Cmd = 'npm'; Args = '--version'; Required = $true },
    @{ Name = 'python'; Cmd = 'python'; Args = '--version'; Required = $true },
    @{ Name = 'uv'; Cmd = 'uv'; Args = '--version'; Required = $false },
    @{ Name = 'rustc'; Cmd = 'rustc'; Args = '--version'; Required = $false },
    @{ Name = 'cargo'; Cmd = 'cargo'; Args = '--version'; Required = $false },
    @{ Name = 'ollama'; Cmd = 'ollama'; Args = '--version'; Required = $false }
)

$missingRequired = 0
foreach ($item in $checks) {
    $found = Get-Command $item.Cmd -ErrorAction SilentlyContinue
    if ($found) {
        $ver = (& $item.Cmd $item.Args 2>&1 | Select-Object -First 1)
        Write-Host "[OK]   $($item.Name.PadRight(8)) $ver" -ForegroundColor Green
    } elseif ($item.Required) {
        Write-Host "[FAIL] $($item.Name.PadRight(8)) NOT FOUND (required)" -ForegroundColor Red
        $missingRequired++
    } else {
        Write-Host "[WARN] $($item.Name.PadRight(8)) NOT FOUND (optional / needed for Tauri or uv)" -ForegroundColor Yellow
    }
}

$wv = Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}' -ErrorAction SilentlyContinue
if ($wv) {
    Write-Host "[OK]   WebView2 $($wv.pv)" -ForegroundColor Green
} else {
    Write-Host "[WARN] WebView2 NOT FOUND (required for Tauri desktop shell)" -ForegroundColor Yellow
}

$vsw = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if ((Test-Path $vsw) -and (& $vsw -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath)) {
    Write-Host "[OK]   MSVC     Build Tools detected" -ForegroundColor Green
} else {
    Write-Host "[WARN] MSVC     NOT FOUND (needed only for compiling Tauri Rust shell)" -ForegroundColor Yellow
}

if ($missingRequired -gt 0) {
    exit 1
}
exit 0
