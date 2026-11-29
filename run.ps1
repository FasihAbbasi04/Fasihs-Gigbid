# Start GigBid locally:  powershell -ExecutionPolicy Bypass -File .\run.ps1
# Uses the project's virtualenv directly, so no activation step and no PATH setup is needed.
param([int]$Port = 8000, [switch]$Reset)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
Set-Location $root
$python = Join-Path $root ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    Write-Host "Creating virtualenv and installing dependencies (first run only)..."
    python -m venv .venv
    & $python -m pip install -e ".[dev]"
}

# Build the web app if it has not been built yet and Node is available.
if (-not (Test-Path "apps\web\dist\index.html")) {
    $npm = Get-Command npm -ErrorAction SilentlyContinue
    if (-not $npm -and (Test-Path "C:\Program Files\nodejs\npm.cmd")) { $env:Path = "C:\Program Files\nodejs;$env:Path"; $npm = $true }
    if ($npm) {
        Push-Location apps\web
        if (-not (Test-Path node_modules)) { npm install --no-audit --no-fund }
        npm run build
        Pop-Location
    } else {
        Write-Warning "Node.js not found: the web app is not built, only the API will be available."
    }
}

$busy = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($busy) {
    $cmd = (Get-CimInstance Win32_Process -Filter "ProcessId=$($busy[0].OwningProcess)").CommandLine
    Write-Error "Port $Port is already in use by: $cmd`nStop that process or run: .\run.ps1 -Port 8001"
}

if ($Reset) { Remove-Item "data\processed\gigbid.db*" -ErrorAction SilentlyContinue; Write-Host "Demo data reset." }

Write-Host "GigBid: http://127.0.0.1:$Port   (sign in: reviewer / gigbid-review)   Ctrl+C to stop"
& $python -m uvicorn apps.api.main:app --host 127.0.0.1 --port $Port
