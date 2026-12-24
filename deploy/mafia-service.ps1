# MafiaParsa Windows service - resident server management (Task Scheduler, no extra software).
#
# Usage (copy/paste, from C:\mafiaparsa):
#   .\deploy\mafia-service.ps1 -Install -Port 8030   # ONE TIME: auto-start at boot + 24/7 watchdog
#   .\deploy\mafia-service.ps1 -Status               # is the task running? is the site up?
#   .\deploy\mafia-service.ps1 -Stop                 # stop server + watchdog (temporary)
#   .\deploy\mafia-service.ps1 -Start                # start again
#   .\deploy\mafia-service.ps1 -Restart
#   .\deploy\mafia-service.ps1 -Uninstall            # remove the boot auto-start
#
# What -Install does:
#   * registers the scheduled task "MafiaParsa" (runs as SYSTEM, at boot, no 72h limit)
#   * a repetition trigger relaunches the watchdog every 5 min if it ever dies
#   * the watchdog (deploy\resident.ps1) probes the site every 30s and restarts
#     the backend after 3 failures - the app becomes resident, console window not needed
#   * starts everything right away and hands over from your console window

param(
    [switch]$Install,
    [switch]$Uninstall,
    [switch]$Start,
    [switch]$Stop,
    [switch]$Restart,
    [switch]$Status,
    [int]$Port = 8030
)

$ErrorActionPreference = "Stop"
$TaskName = "MafiaParsa"
$RepoRoot = Split-Path -Parent $PSScriptRoot

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    (New-Object Security.Principal.WindowsPrincipal($id)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Invoke-Elevated {
    # relaunch self with admin rights, preserving the given switches
    $argList = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $PSCommandPath)
    foreach ($k in $PSBoundParameters.Keys) {
        $v = $PSBoundParameters[$k]
        if ($v -is [bool] -or $v -is [System.Management.Automation.SwitchParameter]) {
            if ($v) { $argList += ("-{0}" -f $k) }
        } else {
            $argList += ("-{0}" -f $k)
            $argList += ("{0}" -f $v)
        }
    }
    Start-Process powershell.exe -ArgumentList $argList -Verb RunAs -Wait
    exit 0
}

# Install/Uninstall/Start/Stop touch the SYSTEM task -> need admin; -Status does not.
if (-not ($Status) -and -not (Test-Admin)) { Invoke-Elevated }

function Get-Task { Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue }

function Format-TaskResult([object]$code) {
    $hex = ("{0:X}" -f $code)
    switch ($hex) {
        "0"        { "OK (0x0)" }
        "1"        { "leftover error from a previous run - benign if the state above is Running" }
        "41301"    { "running (0x41301)" }
        "800710E0" { "benign - the 5-min trigger found a watchdog already running (0x800710E0)" }
        default    { ("0x{0} - check logs\resident.log" -f $hex) }
    }
}

function Probe-Http([int]$p) {
    try {
        $r = Invoke-WebRequest -Uri ("http://127.0.0.1:{0}/" -f $p) -UseBasicParsing -TimeoutSec 5
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

function Get-PortOwnerPids([int]$p) {
    try {
        return (Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty OwningProcess -Unique)
    } catch { return @() }
}

function Stop-ServerProcesses([int]$p) {
    foreach ($procId in (Get-PortOwnerPids $p)) {
        try { Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue } catch { }
    }
}

if ($Install) {
    if (-not (Test-Path (Join-Path $RepoRoot "backend\app\main.py"))) {
        Write-Error ("backend\app\main.py not found at {0} - run this from the repository deploy folder." -f $RepoRoot)
    }
    if (-not (Test-Path (Join-Path $RepoRoot "frontend\dist\index.html"))) {
        Write-Warning "frontend\dist is missing - run .\deploy\fix-server.ps1 first, otherwise the site opens blank."
    }

    # resolve python in the (admin) user context NOW and store it: the SYSTEM
    # account may have a different PATH, so the watchdog needs an absolute path
    $venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
    $pythonPath = $null
    if (Test-Path $venvPython) { $pythonPath = $venvPython }
    else { $pythonPath = (Get-Command python.exe -ErrorAction SilentlyContinue).Source }
    if (-not $pythonPath) { Write-Error "python not found - repair the backend first: .\deploy\fix-server.ps1" }
    @{ python = $pythonPath; port = $Port } | ConvertTo-Json |
        Set-Content -Path (Join-Path $PSScriptRoot "service-config.json") -Encoding UTF8
    Write-Host ("  python for the service: {0}" -f $pythonPath) -ForegroundColor DarkGray

    # task action: hidden watchdog, started at boot and re-checked every 5 min
    $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument (
        "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"{0}`" -Port {1}" -f
        (Join-Path $PSScriptRoot "resident.ps1"), $Port)
    $triggerBoot = New-ScheduledTaskTrigger -AtStartup
    $triggerWatch = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) `
        -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration (New-TimeSpan -Days 3650)
    $settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Seconds 0) `
        -MultipleInstances IgnoreNew -StartWhenAvailable `
        -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
    $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    Register-ScheduledTask -TaskName $TaskName -Action $action `
        -Trigger @($triggerBoot, $triggerWatch) -Settings $settings -Principal $principal -Force | Out-Null
    Write-Host ("Task '{0}' installed: auto-start at boot, watchdog every 5 min, runs as SYSTEM." -f $TaskName) -ForegroundColor Green

    # hand over from the current console server to the watchdog right now
    Start-ScheduledTask -TaskName $TaskName
    Write-Host "Started. Waiting for the first health check (up to 60s) ..." -ForegroundColor DarkGray
    $up = $false
    for ($i = 0; $i -lt 12; $i++) {
        Start-Sleep -Seconds 5
        if (Probe-Http $Port) { $up = $true; break }
    }
    if ($up) {
        Write-Host ("OK: http://localhost:{0} is up and STAYS up (resident mode)." -f $Port) -ForegroundColor Green
        Write-Host "You can close this window and every other console - the server keeps running." -ForegroundColor Green
    } else {
        Write-Host "Server did not answer within 60s - check logs\resident.log and logs\server.log." -ForegroundColor Yellow
        Write-Host "The watchdog keeps retrying automatically." -ForegroundColor Yellow
    }
    Write-Host "Status anytime:  .\deploy\mafia-service.ps1 -Status"
    Write-Host "Stop temporarily: .\deploy\mafia-service.ps1 -Stop   |  remove from boot: -Uninstall"
    exit 0
}

if ($Uninstall) {
    if (Get-Task) {
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host ("Task '{0}' removed (no more auto-start)." -f $TaskName) -ForegroundColor Green
    } else {
        Write-Host ("Task '{0}' was not installed." -f $TaskName)
    }
    Start-Sleep -Seconds 2
    Stop-ServerProcesses $Port
    Write-Host ("Server on port {0} stopped." -f $Port) -ForegroundColor Green
    Write-Host "WARNING: the site is now DOWN and boot auto-start is off." -ForegroundColor Yellow
    Write-Host ("To bring it back:  .\deploy\mafia-service.ps1 -Install -Port {0}" -f $Port)
    exit 0
}

if ($Stop) {
    if (Get-Task) { Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue }  # stops the watchdog too
    Start-Sleep -Seconds 2
    Stop-ServerProcesses $Port
    Write-Host "Stopped (watchdog + server). Start again: .\deploy\mafia-service.ps1 -Start" -ForegroundColor Green
    exit 0
}

if ($Start) {
    if (Get-Task) { Start-ScheduledTask -TaskName $TaskName }
    else {
        Start-Process powershell.exe -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", (Join-Path $PSScriptRoot "resident.ps1"), "-Port", $Port
    }
    $up = $false
    for ($i = 0; $i -lt 12; $i++) {
        Start-Sleep -Seconds 5
        if (Probe-Http $Port) { $up = $true; break }
    }
    if ($up) { Write-Host ("OK: http://localhost:{0} is up." -f $Port) -ForegroundColor Green }
    else { Write-Host "Server did not answer within 60s - the watchdog keeps retrying; check logs\resident.log." -ForegroundColor Red }
    exit 0
}

if ($Restart) {
    if (Get-Task) {
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2
        Stop-ServerProcesses $Port
        Start-ScheduledTask -TaskName $TaskName
    } else {
        Stop-ServerProcesses $Port
        Start-Process powershell.exe -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", (Join-Path $PSScriptRoot "resident.ps1"), "-Port", $Port
    }
    $up = $false
    for ($i = 0; $i -lt 12; $i++) {
        Start-Sleep -Seconds 5
        if (Probe-Http $Port) { $up = $true; break }
    }
    if ($up) { Write-Host ("OK: http://localhost:{0} restarted and is up." -f $Port) -ForegroundColor Green }
    else { Write-Host "Restart is taking longer - the watchdog keeps retrying; check logs\resident.log." -ForegroundColor Yellow }
    exit 0
}

if ($Status) {
    $t = Get-Task
    if (-not $t) {
        Write-Host "NOT installed - resident mode is off."
        Write-Host ("Run: .\deploy\mafia-service.ps1 -Install -Port {0}" -f $Port)
        if (Probe-Http $Port) { Write-Host ("(a plain server IS running on port {0} right now)" -f $Port) -ForegroundColor Yellow }
        exit 0
    }
    $info = Get-ScheduledTaskInfo -TaskName $TaskName
    Write-Host ("Task     : {0} ({1})" -f $TaskName, $t.State)
    Write-Host ("Last run : {0}   result: {1}" -f $info.LastRunTime, (Format-TaskResult $info.LastTaskResult))
    if (Probe-Http $Port) {
        Write-Host ("Server   : UP   http://localhost:{0}" -f $Port) -ForegroundColor Green
    } else {
        Write-Host "Server   : DOWN - the watchdog will restart it automatically within a minute." -ForegroundColor Red
        foreach ($lg in @((Join-Path $RepoRoot "logs\server.err.log"), (Join-Path $RepoRoot "logs\server.log"))) {
            if (Test-Path $lg) {
                Write-Host ("--- last lines of logs\{0} (why it fails) ---" -f (Split-Path -Leaf $lg)) -ForegroundColor DarkGray
                Get-Content $lg -Tail 10 | ForEach-Object { Write-Host $_ -ForegroundColor DarkGray }
            }
        }
    }
    Write-Host "Logs     : logs\resident.log (events) + logs\server.log + logs\server.err.log (uvicorn output)"
    exit 0
}

Write-Host "Nothing to do. Usage: -Install / -Status / -Start / -Stop / -Restart / -Uninstall  (add -Port if not 8030)"
