# MafiaParsa - Windows installer (PowerShell 5.1+)
# If this script lives inside a cloned repo (deploy next to backend\), it
# installs IN that repo. Otherwise it clones the repository first.
# It aborts with a clear error as soon as any step fails.
# Usage:
#   .\deploy\install.ps1 [-RepoUrl <url>] [-InstallDir <path>]

param(
    [string]$RepoUrl = "https://github.com/sjalilvand/Mafiaparsa.git",
    [string]$InstallDir = ""
)

$ErrorActionPreference = "Stop"
Write-Host "===== MafiaParsa installer =====" -ForegroundColor Yellow

$repoCandidate = Split-Path -Parent $PSScriptRoot   # folder that contains deploy\

# -------------------------------------------------------- decide the root --
if (-not $InstallDir) {
    if (Test-Path (Join-Path $repoCandidate "backend\app")) {
        $InstallDir = $repoCandidate    # running from inside the repo itself
    } else {
        $InstallDir = Join-Path $PWD "mafia-platform"
    }
}
Write-Host "Install directory: $InstallDir"

# ------------------------------------------------------------- 1. checks --
$missing = @()
foreach ($cmd in @("git", "python", "node", "npm")) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { $missing += $cmd }
}
if ($missing.Count -gt 0) {
    Write-Error ("Missing tools: " + ($missing -join ", ") +
        "  ->  install Git, Python 3.11+, Node.js 18+ first." +
        "  git: https://git-scm.com/downloads   python: https://www.python.org/downloads/   node: https://nodejs.org")
}

# ----------------------------------------------------------- 2. clone/pull --
if (Test-Path (Join-Path $InstallDir "backend\app")) {
    Write-Host "[2/4] Existing repository detected - trying a fast git pull ..."
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    git -C $InstallDir pull --ff-only 2>&1 | Out-Null
    $pullOk = ($LASTEXITCODE -eq 0)
    $ErrorActionPreference = $prevEap
    if (-not $pullOk) {
        Write-Warning "git pull skipped (local changes or offline). Continuing with the current files."
    }
} else {
    Write-Host "[2/4] Cloning $RepoUrl into $InstallDir ..."
    git clone $RepoUrl $InstallDir
    if ($LASTEXITCODE -ne 0) { Write-Error "git clone failed." }
}

# ------------------------------------------------------- 3. backend deps --
Write-Host "[3/4] Creating Python venv and installing backend requirements ..."
$venvDir = Join-Path $InstallDir ".venv"
if (-not (Test-Path (Join-Path $venvDir "Scripts\python.exe"))) {
    python -m venv $venvDir
    if ($LASTEXITCODE -ne 0) { Write-Error "python -m venv failed." }
}
$py = Join-Path $venvDir "Scripts\python.exe"
& $py -m pip install --upgrade pip --quiet
if ($LASTEXITCODE -ne 0) { Write-Error "pip upgrade failed." }
& $py -m pip install -r (Join-Path $InstallDir "backend\requirements.txt")
if ($LASTEXITCODE -ne 0) { Write-Error "pip install of backend requirements failed." }
& $py -c "import fastapi, sqlalchemy, uvicorn"
if ($LASTEXITCODE -ne 0) { Write-Error "Backend dependencies are not importable inside the venv." }

# ------------------------------------------------------ 4. frontend build --
Write-Host "[4/4] Installing npm packages and building the frontend ..."
Push-Location (Join-Path $InstallDir "frontend")
try {
    npm install --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { Write-Error "npm install failed." }
    npm run build
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Frontend build failed. Common cause: a stray postcss.config.mjs in a parent folder - this repo's vite.config.ts ignores it, so make sure you pulled the latest version (git pull)."
    }
    if (-not (Test-Path "dist\index.html")) { Write-Error "Build finished but dist\index.html is missing." }
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "===== Install finished successfully =====" -ForegroundColor Green
Write-Host "To start the app:"
Write-Host "  .\deploy\run.ps1            (from $InstallDir)"
Write-Host "Then open http://localhost:8000 (the API docs are at /docs)."
