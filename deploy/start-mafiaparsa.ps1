$Root = "C:\mafiaparsa"
$Backend = Join-Path $Root "backend"
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$LogDir = Join-Path $Root "logs"
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

$envFile = Join-Path $Backend ".env"
if (Test-Path $envFile) {
    Get-Content $envFile | ForEach-Object {
        if ($_ -match '^\s*([^#=]+)=(.*)$') {
            [Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim(), "Process")
        }
    }
}

$logFile = Join-Path $LogDir "uvicorn.log"
$cmd = "`"$Python`" -m uvicorn app.main:app --host 0.0.0.0 --port 8030 --proxy-headers 1>>`"$logFile`" 2>&1"
Set-Location $Backend
cmd.exe /d /c $cmd

