# MafiaParsa - run script (Windows)
# Starts the FastAPI backend which also serves the built frontend at /.
# If the venv or the frontend build is missing, it runs the installer first.
# Usage:
#   .\deploy\run.ps1 [-Port 8000]
# You can run it from ANY folder with the absolute path, e.g.:
#   & C:\mafiaparsa\deploy\run.ps1 -Port 8030

param(
    [int]$Port = 8000,
    [switch]$KillPort
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

Write-Host ""
Write-Host "MafiaParsa - running from: $RepoRoot" -ForegroundColor DarkGray
Write-Host "Correct usage (copy/paste):  .\deploy\run.ps1 -Port $Port" -ForegroundColor DarkGray
Write-Host "(Common typos that fail: depoy/runps1/-ort - the right words are deploy\run.ps1 and -Port)" -ForegroundColor DarkGray
Write-Host ""

if (-not (Test-Path (Join-Path $RepoRoot "backend\app\main.py"))) {
    Write-Error ("backend\app\main.py not found at $RepoRoot - run .\deploy\install.ps1 from the repository that contains deploy\.")
}

# Auto-install when the venv is missing (first run after a fresh clone).
$venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "Python venv not found - running the installer first ..." -ForegroundColor Yellow
    & (Join-Path $PSScriptRoot "install.ps1") -InstallDir $RepoRoot
}
$venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Error "venv python still missing after installer - check the installer output above."
}

# Sanity check: backend deps must be importable inside THIS venv.
& $venvPython -c "import fastapi, sqlalchemy, uvicorn"
if ($LASTEXITCODE -ne 0) {
    Write-Host "Backend dependencies missing in venv - reinstalling ..." -ForegroundColor Yellow
    & $venvPython -m pip install -r (Join-Path $RepoRoot "backend\requirements.txt")
    if ($LASTEXITCODE -ne 0) { Write-Error "pip install failed." }
}

# Port check with a clear, actionable message (and optional auto-kill of stale python).
$conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
    Select-Object -First 1
if ($conn) {
    $proc = Get-Process -Id $conn.OwningProcess -ErrorAction SilentlyContinue
    $pname = "unknown"
    if ($proc) { $pname = $proc.ProcessName }
    $occPid = $conn.OwningProcess
    if ($KillPort -and $pname -match '^python') {
        Stop-Process -Id $occPid -Force
        Write-Host "Killed stale python process '$pname' (PID $occPid) that held port $Port." -ForegroundColor Green
        Start-Sleep -Seconds 1
    } else {
        Write-Error ("Port $Port is in use by '$pname' (PID $occPid)." +
            "  Fix automatically:  .\deploy\run.ps1 -Port $Port -KillPort" +
            "   OR kill manually:  Stop-Process -Id $occPid -Force" +
            "   OR pick another port:  .\deploy\run.ps1 -Port 8001")
    }
}

$env:OTP_DEV_MODE = if ($env:OTP_DEV_MODE) { $env:OTP_DEV_MODE } else { "true" }

Write-Host "===== Starting MafiaParsa =====" -ForegroundColor Yellow
Write-Host "Backend + frontend: http://localhost:$Port"
Write-Host "API docs (Swagger): http://localhost:$Port/docs"
Write-Host "OTP dev mode is ON -> the login code is displayed on the login screen."
Write-Host "Press Ctrl+C to stop."
Write-Host ""

Start-Process "http://localhost:$Port"

Push-Location (Join-Path $RepoRoot "backend")
try {
    & $venvPython -m uvicorn app.main:app --host 0.0.0.0 --port $Port
} finally {
    Pop-Location
}
