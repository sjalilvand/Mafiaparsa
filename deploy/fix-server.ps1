# MafiaParsa - one-stop server repair (Windows PowerShell 5.1+)
# Fixes the most common server problems in one command:
#   Step 1) Local git conflicts - typical cause: extracting mafiaparsa-source.zip
#           OVER the git repository. The ZIP is only for a FRESH folder without git.
#           backend\.env, .venv and logs are NOT touched by the repair.
#   Step 2) Frontend build: missing or older than the current code -> npm install + build.
#   Step 3) A stale python/uvicorn process holding the app port (killed only if python).
# Usage:
#   .\deploy\fix-server.ps1                             # git repair + build check
#   .\deploy\fix-server.ps1 -Start                      # ... then start on port 8030
#   .\deploy\fix-server.ps1 -Start -Port 8000           # ... then start on port 8000
#   .\deploy\fix-server.ps1 -KillPortOnly -Port 8030    # only free the port
#   .\deploy\fix-server.ps1 -KeepChanges                # stash local edits before reset
#                                                         (recoverable: git stash list)

param(
    [switch]$Start,
    [int]$Port = 8030,
    [switch]$KillPortOnly,
    [switch]$KeepChanges
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

function Remove-PortOwner {
    param([int]$Port)
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if (-not $conn) {
        Write-Host "Port $Port is free."
        return
    }
    $proc = Get-Process -Id $conn.OwningProcess -ErrorAction SilentlyContinue
    $pname = "unknown"
    if ($proc) { $pname = $proc.ProcessName }
    $occPid = $conn.OwningProcess
    if ($pname -match '^python') {
        Stop-Process -Id $occPid -Force
        Write-Host "Killed stale python process '$pname' (PID $occPid) that held port $Port." -ForegroundColor Green
        Start-Sleep -Seconds 1
    } else {
        Write-Warning ("Port $Port is held by '$pname' (PID $occPid) - NOT killed automatically." +
            " If you are sure it is stale:  Stop-Process -Id $occPid -Force")
    }
}

function Update-FrontendBuild {
    param([string]$RepoRoot)
    $distIndex = Join-Path $RepoRoot "frontend\dist\index.html"
    $needBuild = $true
    if (Test-Path $distIndex) {
        $built = (Get-Item $distIndex).LastWriteTime
        $headDate = git log -1 --format=%cI
        $head = [datetime]::Parse($headDate)
        if ($built -gt $head) { $needBuild = $false }
    }
    if (-not $needBuild) {
        Write-Host "  frontend build is up to date - skipping npm." -ForegroundColor DarkGray
        return
    }
    Write-Host "  frontend build is missing or older than the current code - running npm install + build (1-3 minutes) ..." -ForegroundColor Yellow
    Push-Location (Join-Path $RepoRoot "frontend")
    try {
        npm install --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { Write-Error "npm install failed." }
        npm run build
        if ($LASTEXITCODE -ne 0) { Write-Error "npm run build failed." }
        if (-not (Test-Path "dist\index.html")) { Write-Error "Build finished but dist\index.html is missing." }
        Write-Host "  frontend rebuilt OK." -ForegroundColor Green
    } finally {
        Pop-Location
    }
}

Write-Host "===== MafiaParsa server repair =====" -ForegroundColor Yellow
Write-Host "Repo root: $RepoRoot"

if (-not (Test-Path (Join-Path $RepoRoot "backend\app\main.py"))) {
    Write-Error "This folder is not the MafiaParsa repository (backend\app\main.py missing)."
}

if ($KillPortOnly) {
    Remove-PortOwner -Port $Port
    return
}

# ------------------------------------------------- step 1: git repair ------
Write-Host ""
Write-Host "Step 1: repairing the git working tree ..."
if ($KeepChanges) {
    Write-Host "  Stashing local edits first (recoverable with: git stash list) ..."
    git stash push -u -m "fix-server auto-stash" 2>&1 | Out-Null
}
$prevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
git fetch origin 2>&1 | Out-Null
$fetchOk = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = $prevEap
if (-not $fetchOk) {
    Write-Warning "git fetch failed (offline / credentials). Local files are kept as they are."
} else {
    git reset --hard origin/main
    if ($LASTEXITCODE -ne 0) { Write-Error "git reset --hard origin/main failed." }
    Write-Host ("  Now at: " + (git log --oneline -1)) -ForegroundColor Green
    Write-Host "  backend\.env, .venv and logs were NOT touched."
}

# ------------------------------- step 2: backend dependencies freshness ----
Write-Host ""
Write-Host "Step 2: checking backend dependencies ..."
$venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (Test-Path $venvPython) {
    & $venvPython -m pip install -r (Join-Path $RepoRoot "backend\requirements.txt") --quiet --disable-pip-version-check
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "pip install failed - run manually:  C:\mafiaparsa\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt"
    } else {
        Write-Host "  backend requirements are up to date." -ForegroundColor Green
    }
} else {
    Write-Host "  venv not found - run.ps1 will install it on start." -ForegroundColor DarkGray
}

# ------------------------------------- step 3: frontend build freshness ----
Write-Host ""
Write-Host "Step 3: checking the frontend build ..."
Update-FrontendBuild -RepoRoot $RepoRoot

# ------------------------------------------------- step 4: start ----------
if ($Start) {
    Write-Host ""
    Write-Host "Step 4: freeing port $Port and starting the app ..."
    Remove-PortOwner -Port $Port
    & (Join-Path $PSScriptRoot "run.ps1") -Port $Port
} else {
    Write-Host ""
    Write-Host "Repair finished." -ForegroundColor Green
    Write-Host "Start the app with:" -ForegroundColor Green
    Write-Host ("  .\deploy\run.ps1 -Port $Port") -ForegroundColor Green
}
