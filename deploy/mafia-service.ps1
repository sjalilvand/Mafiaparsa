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
    Write-Host "Started. Waiting for the first health check (about 20s) ..." -ForegroundColor DarkGray
    Start-Sleep -Seconds 20
    if (Probe-Http $Port) {
        Write-Host ("OK: http://localhost:{0} is up and STAYS up (resident mode)." -f $Port) -ForegroundColor Green
        Write-Host "You can close this window and every other console - the server keeps running." -ForegroundColor Green
    } else {
        Write-Host "Server is still warming up - check logs\resident.log and logs\server.log." -ForegroundColor Yellow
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
    Start-Sleep -Seconds 15
    if (Probe-Http $Port) { Write-Host ("OK: http://localhost:{0} is up." -f $Port) -ForegroundColor Green }
    else { Write-Host "Warming up - check logs\resident.log." -ForegroundColor Yellow }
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
    Start-Sleep -Seconds 15
    if (Probe-Http $Port) { Write-Host ("OK: http://localhost:{0} restarted and is up." -f $Port) -ForegroundColor Green }
    else { Write-Host "Restarting - check logs\resident.log." -ForegroundColor Yellow }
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
    Write-Host ("Last run : {0}   result: 0x{1:X}" -f $info.LastRunTime, $info.LastTaskResult)
    if (Probe-Http $Port) {
        Write-Host ("Server   : UP   http://localhost:{0}" -f $Port) -ForegroundColor Green
    } else {
        Write-Host "Server   : DOWN - the watchdog will restart it automatically within a minute." -ForegroundColor Red
    }
    Write-Host "Logs     : logs\resident.log (events) + logs\server.log (uvicorn output)"
    exit 0
}

Write-Host "Nothing to do. Usage: -Install / -Status / -Start / -Stop / -Restart / -Uninstall  (add -Port if not 8030)"
