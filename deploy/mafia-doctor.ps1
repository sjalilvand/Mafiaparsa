# MafiaParsa doctor - one-shot diagnosis: why will the backend not start?
# Read-only checks + one hidden test start; if the test server works it is
# LEFT RUNNING (the watchdog adopts it automatically). Safe to re-run.
#
#   .\deploy\mafia-doctor.ps1
#   .\deploy\mafia-doctor.ps1 -Port 8030

param([int]$Port = 8030)

$ErrorActionPreference = "Continue"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$LogsDir = Join-Path $RepoRoot "logs"
$ServerLog = Join-Path $LogsDir "server.log"
$ServerErrLog = Join-Path $LogsDir "server.err.log"
$ResidentLog = Join-Path $LogsDir "resident.log"
$ResidentScript = Join-Path $PSScriptRoot "resident.ps1"

function Section([string]$t) {
    Write-Host ""
    Write-Host ("=== {0} ===" -f $t) -ForegroundColor Cyan
}

function Tail([string]$path, [int]$n) {
    if (Test-Path $path) {
        Get-Content $path -Tail $n | ForEach-Object { Write-Host $_ -ForegroundColor DarkGray }
    } else {
        Write-Host ("(not found: {0})" -f $path) -ForegroundColor DarkGray
    }
}

function Get-PortOwners {
    try {
        return (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty OwningProcess -Unique)
    } catch { return @() }
}

Section "1. deployed scripts"
if ((Test-Path $ResidentScript) -and (Select-String -Path $ResidentScript -Pattern "RedirectStandardError" -Quiet)) {
    Write-Host "resident.ps1: FIXED version deployed (direct process start)" -ForegroundColor Green
} else {
    Write-Host "resident.ps1: OLD/BROKEN version - replace it with the new file from the chat!" -ForegroundColor Red
}

Section "2. python / venv"
$py = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (Test-Path $py) {
    Write-Host ("venv python : {0}" -f $py) -ForegroundColor Green
    $cfgPath = Join-Path $RepoRoot ".venv\pyvenv.cfg"
    if (Test-Path $cfgPath) {
        $homeLine = (Get-Content $cfgPath | Where-Object { $_ -like "home*" } | Select-Object -First 1)
        Write-Host $homeLine -ForegroundColor DarkGray
        if ($homeLine -match "^home\s*=\s*(.+)$") {
            $basePath = $Matches[1].Trim()
            if (Test-Path $basePath) {
                Write-Host "base python : exists - venv is healthy" -ForegroundColor Green
            } else {
                Write-Host ("base python : MISSING ({0}) - the venv is broken, run .\deploy\fix-server.ps1" -f $basePath) -ForegroundColor Red
            }
        }
    }
} else {
    Write-Host ("venv python : NOT FOUND ({0}) - run .\deploy\fix-server.ps1" -f $py) -ForegroundColor Red
    $py = $null
}

Section "3. backend files"
foreach ($f in @("backend\app\main.py", "backend\.env", "frontend\dist\index.html")) {
    $p = Join-Path $RepoRoot $f
    if (Test-Path $p) { Write-Host ("ok          {0}" -f $f) -ForegroundColor Green }
    else { Write-Host ("MISSING     {0}" -f $f) -ForegroundColor Red }
}

Section "4. uvicorn import test"
if ($py) {
    & $py -m uvicorn --version 2>&1 | ForEach-Object { Write-Host ("uvicorn     : {0}" -f $_) }
} else {
    Write-Host "skipped - no venv python" -ForegroundColor Yellow
}

Section "5. port"
$owners = Get-PortOwners
if ($owners) {
    foreach ($o in $owners) {
        Write-Host ("port {0} is TAKEN by PID {1} ({2})" -f $Port, $o, (Get-Process -Id $o -ErrorAction SilentlyContinue).ProcessName) -ForegroundColor Yellow
    }
} else {
    Write-Host ("port {0} is free" -f $Port) -ForegroundColor Green
}

Section "6. scheduled task action"
try {
    $t = Get-ScheduledTask -TaskName "MafiaParsa" -ErrorAction Stop
    foreach ($a in $t.Actions) {
        Write-Host ("{0} {1}" -f $a.Execute, $a.Arguments) -ForegroundColor DarkGray
    }
} catch {
    Write-Host "task 'MafiaParsa' is not installed" -ForegroundColor Yellow
}

Section "7. recent logs"
Write-Host "-- logs\resident.log --" -ForegroundColor DarkGray
Tail $ResidentLog 20
Write-Host "-- logs\server.log --" -ForegroundColor DarkGray
Tail $ServerLog 20
Write-Host "-- logs\server.err.log --" -ForegroundColor DarkGray
Tail $ServerErrLog 20

Section "8. live test start (exactly like the watchdog)"
if (-not $py) {
    Write-Host "skipped - no venv python; repair first with .\deploy\fix-server.ps1" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Paste this whole doctor output into the chat."
    exit 0
}
foreach ($o in (Get-PortOwners)) { Stop-Process -Id $o -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 1
try {
    Start-Process -FilePath $py `
        -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "$Port") `
        -WorkingDirectory (Join-Path $RepoRoot "backend") -WindowStyle Hidden `
        -RedirectStandardOutput $ServerLog -RedirectStandardError $ServerErrLog | Out-Null
    Write-Host "started hidden - probing for 20s ..." -ForegroundColor DarkGray
} catch {
    Write-Host ("Start-Process FAILED: {0}" -f $_.Exception.Message) -ForegroundColor Red
    Write-Host ""
    Write-Host "Paste this whole doctor output into the chat."
    exit 1
}
$ok = $false
for ($i = 0; $i -lt 10; $i++) {
    Start-Sleep -Seconds 2
    try {
        $r = Invoke-WebRequest -Uri ("http://127.0.0.1:{0}/" -f $Port) -UseBasicParsing -TimeoutSec 5
        if ($r.StatusCode -eq 200) { $ok = $true; break }
    } catch { }
}
if ($ok) {
    Write-Host ("SUCCESS: server works on port {0} and is LEFT RUNNING." -f $Port) -ForegroundColor Green
    Write-Host "The watchdog adopts it automatically. Check: .\deploy\mafia-service.ps1 -Status" -ForegroundColor Green
} else {
    Write-Host "STILL FAILING - here is the exact error:" -ForegroundColor Red
    Write-Host "-- logs\server.err.log --" -ForegroundColor DarkGray
    Tail $ServerErrLog 20
    Write-Host "-- logs\server.log --" -ForegroundColor DarkGray
    Tail $ServerLog 20
}
Write-Host ""
Write-Host "Paste this whole doctor output into the chat."
