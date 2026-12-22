# MafiaParsa - production-style start (Windows Server, PowerShell 5.1+)
# Loads backend\.env (DATABASE_URL, OTP_DEV_MODE, VOICE_ICE_SERVERS_JSON, ...),
# writes logs to logs\uvicorn.log and runs uvicorn in the foreground.
# Usage (from any folder):
#   & C:\mafiaparsa\deploy\start-mafiaparsa.ps1            # port 8030 (default)
#   & C:\mafiaparsa\deploy\start-mafiaparsa.ps1 -Port 8000

param(
    [int]$Port = 8030,
    [switch]$KillPort
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $RepoRoot "backend"
$Python = Join-Path $RepoRoot ".venv\Scripts\python.exe"

Write-Host ""
Write-Host "===== MafiaParsa (production start) =====" -ForegroundColor Yellow
Write-Host "Repo root: $RepoRoot"
Write-Host "Port:      $Port"
Write-Host "Log file:  $(Join-Path $RepoRoot 'logs\uvicorn.log')"

if (-not (Test-Path (Join-Path $Backend "app\main.py"))) {
    Write-Error ("backend\app\main.py not found under $RepoRoot - make sure the repository is complete (git pull) and run this script via its absolute path.")
}

# Auto-install when the venv is missing.
if (-not (Test-Path $Python)) {
    Write-Host "Python venv not found - running the installer first ..." -ForegroundColor Yellow
    & (Join-Path $PSScriptRoot "install.ps1") -InstallDir $RepoRoot
}
if (-not (Test-Path $Python)) {
    Write-Error "venv python still missing after installer - check the installer output above."
}

# Load backend\.env into this process (values here override defaults).
$envFile = Join-Path $Backend ".env"
if (Test-Path $envFile) {
    Write-Host "Loading .env: $envFile"
    Get-Content $envFile | ForEach-Object {
        if ($_ -match '^\s*([^#=]+)=(.*)$') {
            [Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim(), "Process")
        }
    }
} else {
    Write-Host "No backend\.env found - defaults are used (SQLite, OTP dev mode ON)." -ForegroundColor DarkGray
}

if (-not $env:OTP_DEV_MODE) { $env:OTP_DEV_MODE = "true" }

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
            "  Fix automatically:  & C:\mafiaparsa\deploy\start-mafiaparsa.ps1 -Port $Port -KillPort" +
            "   OR kill manually:  Stop-Process -Id $occPid -Force" +
            "   OR pick another port:  & C:\mafiaparsa\deploy\start-mafiaparsa.ps1 -Port 8031")
    }
}

New-Item -ItemType Directory -Path (Join-Path $RepoRoot "logs") -Force | Out-Null
$logFile = Join-Path $RepoRoot "logs\uvicorn.log"

Write-Host ""
Write-Host "Starting backend + frontend on http://0.0.0.0:$Port  (press Ctrl+C to stop)" -ForegroundColor Green
Write-Host "Game address for players: http://<server-ip>:$Port"
Write-Host ""

Push-Location $Backend
try {
    & $Python -m uvicorn app.main:app --host 0.0.0.0 --port $Port --proxy-headers *>> $logFile
} finally {
    Pop-Location
}
