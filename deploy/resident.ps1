# MafiaParsa resident watchdog — keeps the server alive 24/7.
# Started by the "MafiaParsa" scheduled task (see deploy\mafia-service.ps1 -Install).
#
# How it works:
#   * probes http://127.0.0.1:<Port>/ every 30 seconds
#   * after 3 failed probes: frees the port, starts the backend hidden
#     (same invocation as run.ps1: venv python + uvicorn app.main:app),
#     appends output to logs\server.log, events to logs\resident.log
#   * if the watchdog itself dies, the task relaunches it within 5 minutes;
#     it then just watches the already-healthy server (no double start)
#
# Manual run (for testing, visible console):
#   .\deploy\resident.ps1 -Port 8030 -Foreground

param(
    [int]$Port = 8030,
    [int]$ProbeIntervalSec = 30,
    [int]$FailThreshold = 3,
    [switch]$Foreground
)

$ErrorActionPreference = "Continue"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$LogsDir = Join-Path $RepoRoot "logs"
New-Item -ItemType Directory -Force -Path $LogsDir | Out-Null
$LogFile = Join-Path $LogsDir "resident.log"
$ServerLog = Join-Path $LogsDir "server.log"
$ConfigFile = Join-Path $PSScriptRoot "service-config.json"

function Write-Log([string]$msg) {
    $line = "{0} [resident] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $msg
    $line | Add-Content -Path $LogFile -Encoding UTF8
}

function Rotate([string]$path, [int]$maxMb) {
    # keep one generation: file.log -> file.log.old (prevents endless growth)
    try {
        if ((Test-Path $path) -and ((Get-Item $path).Length -gt ($maxMb * 1MB))) {
            Move-Item $path ($path + ".old") -Force
        }
    } catch { }
}

function Quote-Path([string]$s) {
    if ($s -like "* *") { return "`"$s`"" }
    return $s
}

function Get-Python {
    # 1) absolute path recorded at install time (needed because the SYSTEM
    #    account may have a different PATH than the user)
    if (Test-Path $ConfigFile) {
        try {
            $cfg = Get-Content $ConfigFile -Raw | ConvertFrom-Json
            if ($cfg.python -and (Test-Path $cfg.python)) { return $cfg.python }
        } catch { }
    }
    # 2) the repo venv - same as run.ps1
    $venv = Join-Path $RepoRoot ".venv\Scripts\python.exe"
    if (Test-Path $venv) { return $venv }
    # 3) python on PATH
    $cmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return $null
}

function Probe {
    try {
        $r = Invoke-WebRequest -Uri ("http://127.0.0.1:{0}/" -f $Port) -UseBasicParsing -TimeoutSec 5
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

function Free-Port {
    try {
        $conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        foreach ($procId in ($conns | Select-Object -ExpandProperty OwningProcess -Unique)) {
            if ($procId -and ($procId -ne $PID)) {
                Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
                Write-Log ("killed stale process (PID {0}) holding port {1}" -f $procId, $Port)
            }
        }
    } catch { }
}

function Start-Server {
    $py = Get-Python
    if (-not $py) {
        Write-Log "ERROR: no python found (venv or PATH). Repair the backend first: .\deploy\fix-server.ps1"
        return $false
    }
    $backend = Join-Path $RepoRoot "backend"
    if (-not (Test-Path (Join-Path $backend "app\main.py"))) {
        Write-Log ("ERROR: backend\app\main.py not found at {0}" -f $RepoRoot)
        return $false
    }
    Rotate $ServerLog 10
    if ($env:OTP_DEV_MODE -ne "false") { $env:OTP_DEV_MODE = "true" }  # same default as run.ps1
    # cmd /c quoting: with no spaces NO quotes at all; with spaces an extra
    # outer pair so cmd preserves the inner ones (same fix as mafia-proxy.ps1 -
    # without it cmd strips the first+last quote and the command breaks)
    $line = ("{0} -m uvicorn app.main:app --host 0.0.0.0 --port {1} >> {2} 2>&1" -f
        (Quote-Path $py), $Port, (Quote-Path $ServerLog))
    if (($py -like "* *") -or ($ServerLog -like "* *")) { $line = "`"$line`"" }
    $cmd = "/c $line"
    try {
        Start-Process -FilePath $env:ComSpec -ArgumentList $cmd -WorkingDirectory $backend -WindowStyle Hidden | Out-Null
        Write-Log ("server started on port {0} (python: {1})" -f $Port, $py)
        return $true
    } catch {
        Write-Log ("ERROR starting server: {0}" -f $_.Exception.Message)
        return $false
    }
}

function Add-ServerLogTail {
    # copy the tail of server.log into resident.log: the watchdog has no
    # console, so without this the start failure reason stays invisible
    if (Test-Path $ServerLog) {
        Write-Log "--- last lines of logs\server.log (why the server fails) ---"
        Get-Content $ServerLog -Tail 15 | ForEach-Object { Write-Log $_ }
    }
}

if ($Foreground) { Write-Host "watchdog in foreground - Ctrl+C stops it (server keeps running)." }

Write-Log ("watchdog started (port {0}, repo {1})" -f $Port, $RepoRoot)
$fails = 0
while ($true) {
    Rotate $LogFile 5
    if (Probe) {
        if ($fails -gt 0) { Write-Log "server healthy again" }
        $fails = 0
        Start-Sleep -Seconds $ProbeIntervalSec
        continue
    }
    $fails++
    if ($fails -lt $FailThreshold) {
        Start-Sleep -Seconds 5
        continue
    }

    Write-Log ("server not responding after {0} probes - restarting ..." -f $fails)
    Free-Port
    Start-Sleep -Seconds 1
    [void](Start-Server)
    $fails = 0
    Start-Sleep -Seconds 12   # warm-up before the next probe cycle
    if (-not (Probe)) { Add-ServerLogTail }
}
