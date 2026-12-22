# MafiaParsa - development mode (Windows)
# Runs the backend with auto-reload AND the Vite dev server with hot reload.
#   backend:  http://localhost:8000  (API + docs)
#   frontend: http://localhost:5173  (proxies /api and /ws to :8000)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

$venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$py = if (Test-Path $venvPython) { $venvPython } else { "python" }

$env:OTP_DEV_MODE = "true"

Write-Host "Starting backend on :8000 (auto-reload) ..." -ForegroundColor Yellow
Start-Process -FilePath $py -ArgumentList "-m", "uvicorn", "app.main:app", "--port", "8000", "--reload" `
    -WorkingDirectory (Join-Path $RepoRoot "backend")

Write-Host "Starting frontend dev server on :5173 ..." -ForegroundColor Yellow
Start-Process "http://localhost:5173"

Push-Location (Join-Path $RepoRoot "frontend")
try {
    npm run dev
} finally {
    Pop-Location
}
