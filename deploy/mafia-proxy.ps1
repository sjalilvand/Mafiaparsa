# MafiaParsa HTTPS proxy (Caddy) - resident, automatic Let's Encrypt certificates.
#
# Prerequisites (one time, in your DNS panel):
#   * DNS A record:  mafia.rosedoctor.ir  ->  the server public IP (e.g. 130.185.73.157)
#   * inbound TCP 80 + 443 open on the VPS firewall / provider security group
#
# Usage (from C:\mafiaparsa):
#   .\deploy\mafia-proxy.ps1 -Install -Domain mafia.rosedoctor.ir -TargetPort 8030
#   .\deploy\mafia-proxy.ps1 -Status
#   .\deploy\mafia-proxy.ps1 -Stop / -Start / -Restart
#   .\deploy\mafia-proxy.ps1 -Uninstall
#
# What -Install does:
#   * puts caddy.exe into <repo>\proxy (auto-download, ~50 MB)
#   * writes <repo>\proxy\Caddyfile:  DOMAIN { reverse_proxy 127.0.0.1:PORT }
#   * opens inbound TCP 80 + 443 in Windows firewall
#   * registers the scheduled task "MafiaParsaProxy" (SYSTEM, at boot, 5-min re-launch)
#     - same pattern as the MafiaParsa watchdog task
#   * starts it; certificates are issued automatically once DNS points here
#
# caddy.exe: if the auto-download fails, copy the provided caddy.exe to
#   C:\mafiaparsa\proxy\caddy.exe manually and run -Install again.

param(
    [switch]$Install,
    [switch]$Uninstall,
    [switch]$Start,
    [switch]$Stop,
    [switch]$Restart,
    [switch]$Status,
    [string]$Domain = "mafia.rosedoctor.ir",
    [int]$TargetPort = 8030
)

$ErrorActionPreference = "Stop"
$TaskName = "MafiaParsaProxy"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ProxyDir = Join-Path $RepoRoot "proxy"
$CaddyExe = Join-Path $ProxyDir "caddy.exe"
$Caddyfile = Join-Path $ProxyDir "Caddyfile"
$CaddyLog = Join-Path $RepoRoot "logs\caddy.log"

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    (New-Object Security.Principal.WindowsPrincipal($id)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Invoke-Elevated {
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

if (-not ($Status) -and -not (Test-Admin)) { Invoke-Elevated }

function Get-Task { Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue }

function Format-TaskResult([object]$code) {
    $hex = ("{0:X}" -f $code)
    switch ($hex) {
        "0"        { "OK (0x0)" }
        "41301"    { "running (0x41301)" }
        "800710E0" { "benign - the 5-min trigger found an instance already running (0x800710E0)" }
        default    { ("0x{0} - check logs\caddy.log" -f $hex) }
    }
}

function Probe-Admin {
    # caddy local admin API - answers as soon as Caddy is up (even without certs)
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:2019/config/" -UseBasicParsing -TimeoutSec 5
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

function Probe-Site([string]$domain) {
    try {
        $r = Invoke-WebRequest -Uri ("https://{0}/" -f $domain) -UseBasicParsing -TimeoutSec 10
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

function Get-CaddyArgs {
    return ("/c `"{0}`" run --config `"{1}`" --adapter caddyfile >> `"{2}`" 2>&1" -f $CaddyExe, $Caddyfile, $CaddyLog)
}

function Ensure-Caddy {
    if (Test-Path $CaddyExe) {
        if ((Get-Item $CaddyExe).Length -gt 30MB) { return $true }
        Write-Warning ("{0} exists but looks too small - re-downloading." -f $CaddyExe)
    }
    New-Item -ItemType Directory -Force -Path $ProxyDir | Out-Null
    Write-Host "Downloading caddy.exe (about 50 MB) ..." -ForegroundColor DarkGray
    try {
        Invoke-WebRequest -Uri "https://caddyserver.com/api/download?os=windows&arch=amd64" `
            -OutFile $CaddyExe -UseBasicParsing -TimeoutSec 600
        if ((Get-Item $CaddyExe).Length -lt 30MB) { throw "downloaded file too small" }
    } catch {
        Write-Error ("Could not download caddy.exe. Copy the provided caddy.exe manually to: {0}  and run -Install again." -f $CaddyExe)
        return $false
    }
    return $true
}

function Write-DnsHint {
    Write-Host ""
    Write-Host "HTTPS is not ready yet - normal until the DNS record points here:" -ForegroundColor Yellow
    Write-Host ("  1) DNS A record:  {0}  ->  your server public IP (see your DNS panel)" -f $Domain)
    Write-Host "  2) inbound TCP 80 + 443 open (Windows firewall done; check the VPS provider panel too)"
    Write-Host ("  3) from the server:  ping {0}   then look at logs\caddy.log for the certificate line" -f $Domain)
    Write-Host "Caddy keeps retrying the certificate automatically - nothing else to run."
}

if ($Install) {
    if (-not (Test-Path (Join-Path $RepoRoot "backend\app\main.py"))) {
        Write-Error ("backend\app\main.py not found at {0} - run this from the repository deploy folder." -f $RepoRoot)
    }
    if (-not (Ensure-Caddy)) { exit 1 }

    # Caddyfile: DOMAIN -> backend ; automatic HTTPS + WebSocket pass-through
    $cfg = "{0} {{`r`n    reverse_proxy 127.0.0.1:{1}`r`n}}`r`n" -f $Domain, $TargetPort
    [System.IO.File]::WriteAllText($Caddyfile, $cfg, (New-Object System.Text.UTF8Encoding($false)))
    Write-Host ("Caddyfile written: {0}  ->  127.0.0.1:{1}" -f $Domain, $TargetPort) -ForegroundColor DarkGray

    # Windows firewall: inbound 80 (Let's Encrypt) + 443 (HTTPS)
    foreach ($p in @(80, 443)) {
        $ruleName = "MafiaParsa proxy TCP $p"
        netsh advfirewall firewall delete rule name="$ruleName" | Out-Null
        netsh advfirewall firewall add rule name="$ruleName" dir=in action=allow protocol=TCP localport=$p | Out-Null
    }
    Write-Host "Windows firewall: inbound TCP 80 + 443 opened." -ForegroundColor DarkGray

    # warn about ports already taken (IIS or anything else blocks ACME)
    foreach ($p in @(80, 443)) {
        $c = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($c) {
            $pname = (Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue).ProcessName
            Write-Warning ("Port {0} is already used by PID {1} ({2}) - Caddy cannot issue certificates while this occupies the port." -f $p, $c.OwningProcess, $pname)
        }
    }

    $action = New-ScheduledTaskAction -Execute $env:ComSpec -Argument (Get-CaddyArgs) -WorkingDirectory $ProxyDir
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
    Write-Host ("Task '{0}' installed: auto-start at boot, 5-min re-launch, runs as SYSTEM." -f $TaskName) -ForegroundColor Green

    Start-ScheduledTask -TaskName $TaskName
    Write-Host "Started. Waiting for the Caddy admin API (up to 60s) ..." -ForegroundColor DarkGray
    $ok = $false
    for ($i = 0; $i -lt 12; $i++) {
        Start-Sleep -Seconds 5
        if (Probe-Admin) { $ok = $true; break }
    }
    if ($ok) {
        Write-Host "HTTPS proxy is running (resident mode)." -ForegroundColor Green
    } else {
        Write-Host "Caddy did not answer - check logs\caddy.log." -ForegroundColor Red
    }
    if (Probe-Site $Domain) {
        Write-Host ("HTTPS OK:  https://{0}" -f $Domain) -ForegroundColor Green
    } else {
        Write-DnsHint
    }
    exit 0
}

if ($Uninstall) {
    if (Get-Task) {
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host ("Task '{0}' removed (no more HTTPS proxy at boot)." -f $TaskName) -ForegroundColor Green
    } else {
        Write-Host ("Task '{0}' was not installed." -f $TaskName)
    }
    Start-Sleep -Seconds 2
    Get-Process caddy -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Write-Host "Caddy stopped." -ForegroundColor Green
    exit 0
}

if ($Stop) {
    if (Get-Task) { Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 2
    Get-Process caddy -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Write-Host "HTTPS proxy stopped. Start again: .\deploy\mafia-proxy.ps1 -Start" -ForegroundColor Green
    exit 0
}

if ($Start) {
    if (Get-Task) { Start-ScheduledTask -TaskName $TaskName }
    else {
        Start-Process -FilePath $env:ComSpec -ArgumentList (Get-CaddyArgs) -WorkingDirectory $ProxyDir -WindowStyle Hidden
    }
    $ok = $false
    for ($i = 0; $i -lt 12; $i++) {
        Start-Sleep -Seconds 5
        if (Probe-Admin) { $ok = $true; break }
    }
    if ($ok) { Write-Host "HTTPS proxy is running." -ForegroundColor Green }
    else { Write-Host "Caddy did not answer within 60s - check logs\caddy.log." -ForegroundColor Red }
    exit 0
}

if ($Restart) {
    if (Get-Task) {
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2
        Get-Process caddy -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-ScheduledTask -TaskName $TaskName
    } else {
        Get-Process caddy -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-Process -FilePath $env:ComSpec -ArgumentList (Get-CaddyArgs) -WorkingDirectory $ProxyDir -WindowStyle Hidden
    }
    $ok = $false
    for ($i = 0; $i -lt 12; $i++) {
        Start-Sleep -Seconds 5
        if (Probe-Admin) { $ok = $true; break }
    }
    if ($ok) { Write-Host "HTTPS proxy restarted." -ForegroundColor Green }
    else { Write-Host "Caddy did not answer within 60s - check logs\caddy.log." -ForegroundColor Red }
    exit 0
}

if ($Status) {
    $t = Get-Task
    if (-not $t) {
        Write-Host "HTTPS proxy NOT installed."
        Write-Host ("Run: .\deploy\mafia-proxy.ps1 -Install -Domain {0} -TargetPort {1}" -f $Domain, $TargetPort)
        exit 0
    }
    $info = Get-ScheduledTaskInfo -TaskName $TaskName
    Write-Host ("Task     : {0} ({1})" -f $TaskName, $t.State)
    Write-Host ("Last run : {0}   result: {1}" -f $info.LastRunTime, (Format-TaskResult $info.LastTaskResult))
    if (Probe-Admin) { Write-Host "Proxy    : running (caddy admin API up)" -ForegroundColor Green }
    else { Write-Host "Proxy    : DOWN - the 5-min trigger will restart it automatically." -ForegroundColor Red }
    if (Probe-Site $Domain) { Write-Host ("HTTPS    : OK   https://{0}" -f $Domain) -ForegroundColor Green }
    else { Write-Host ("HTTPS    : not ready yet - DNS/certificate pending (see hint below).") -ForegroundColor Yellow }
    Write-Host "Logs     : logs\caddy.log"
    exit 0
}

Write-Host "Nothing to do. Usage: -Install / -Status / -Start / -Stop / -Restart / -Uninstall  (-Domain / -TargetPort)"
