# Mafiaparsa mobile bootstrap — prepares the Android project and fixes the
# classic "app cannot reach the server" error on Android 9+:
#   * release APK has no INTERNET permission by default
#   * cleartext (http://) traffic is blocked unless usesCleartextTraffic=true
# Usage (from C:\mafiaparsa):
#   .\deploy\fix-mobile.ps1                          # prepare + fix manifest
#   .\deploy\fix-mobile.ps1 -Build                   # + build release APK
#   .\deploy\fix-mobile.ps1 -Run                     # + run on a device
#   .\deploy\fix-mobile.ps1 -BaseUrl http://192.168.1.10:8030 -Run

param(
    [string]$BaseUrl = "http://130.185.73.157:8030",
    [string]$AppVersion = "1.0.0",
    [string]$Notes = "",
    [switch]$Build,
    [switch]$Run
)

$ErrorActionPreference = "Stop"

function Step($msg) { Write-Host ""
    Write-Host $msg -ForegroundColor Cyan }

$RepoRoot = Split-Path -Parent $PSScriptRoot
$MobileDir = Join-Path $RepoRoot "mobile"

# ------------------------------------------------------------ step 1: flutter --
Step "Step 1: checking Flutter ..."
try {
    flutter --version | Select-Object -First 1 | Write-Host
} catch {
    Write-Error "Flutter not found. Install Flutter SDK first: https://docs.flutter.dev/get-started/install/windows"
    exit 1
}

Push-Location $MobileDir
try {
    # --------------------------------------- step 2: android platform files --
    Step "Step 2: generating the Android platform (flutter create .) ..."
    flutter create . --platforms=android
    if ($LASTEXITCODE -ne 0) { Write-Error "flutter create failed."; exit 1 }

    # ------------------------------------ step 3: manifest networking fix ----
    Step "Step 3: patching AndroidManifest.xml (INTERNET + cleartext http) ..."
    $manifest = Join-Path $MobileDir "android\app\src\main\AndroidManifest.xml"
    if (-not (Test-Path $manifest)) { Write-Error "AndroidManifest.xml not found."; exit 1 }
    $content = [System.IO.File]::ReadAllText($manifest)
    $changed = $false

    if ($content -notlike "*android.permission.INTERNET*") {
        $content = $content.Replace(
            "<application",
            "    <uses-permission android:name=`"android.permission.INTERNET`" />`n    <application")
        $changed = $true
        Write-Host "  + INTERNET permission added." -ForegroundColor Green
    }
    if ($content -notlike "*usesCleartextTraffic*") {
        $content = $content.Replace(
            "<application",
            "<application`n        android:usesCleartextTraffic=`"true`"")
        $changed = $true
        Write-Host "  + usesCleartextTraffic=true added (needed for http:// servers)." -ForegroundColor Green
    }
    if ($content -like '*android:label="mafiaparsa"*') {
        $content = $content.Replace('android:label="mafiaparsa"', 'android:label="MafiaParsa"')
        $changed = $true
        Write-Host "  + app label set to MafiaParsa." -ForegroundColor Green
    }
    if ($changed) {
        [System.IO.File]::WriteAllText($manifest, $content, (New-Object System.Text.UTF8Encoding($false)))
    } else {
        Write-Host "  manifest already patched - nothing to do." -ForegroundColor DarkGray
    }

    # ------------------------------------------------------- step 4: pub get --
    Step "Step 4: flutter pub get ..."
    flutter pub get
    if ($LASTEXITCODE -ne 0) { Write-Error "flutter pub get failed."; exit 1 }

    # --------------------------------------------------- step 5: run / build --
    if ($Run) {
        Step "Step 5: running on device (MAFIA_BASE_URL=$BaseUrl) ..."
        flutter run --dart-define=MAFIA_BASE_URL=$BaseUrl
    } elseif ($Build) {
        Step "Step 5: building release APK (MAFIA_BASE_URL=$BaseUrl) ..."
        flutter build apk --release --dart-define=MAFIA_BASE_URL=$BaseUrl
        if ($LASTEXITCODE -ne 0) { Write-Error "APK build failed."; exit 1 }
        $apk = Join-Path $MobileDir "build\app\outputs\flutter-apk\app-release.apk"
        Write-Host ""
        Write-Host "APK ready: $apk" -ForegroundColor Green

        # ------------------------- step 6: publish into the download/QR hub --
        Step "Step 6: publishing APK to the web download page (backend\uploads\app) ..."
        $BackendAppDir = Join-Path $RepoRoot "backend\uploads\app"
        New-Item -ItemType Directory -Force -Path $BackendAppDir | Out-Null
        $safeVersion = ($AppVersion -replace '[^0-9A-Za-z._-]', '_')
        $storedName = "mafiaparsa_v$($safeVersion).apk"
        Copy-Item $apk -Destination (Join-Path $BackendAppDir $storedName) -Force
        $meta = [ordered]@{
            filename    = "MafiaParsa-$($safeVersion).apk"
            stored_name = $storedName
            version     = $safeVersion
            notes       = $Notes
            uploaded_at = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ss.ffffffZ")
        }
        $metaJson = ($meta | ConvertTo-Json)
        [System.IO.File]::WriteAllText(
            (Join-Path $BackendAppDir "meta.json"),
            $metaJson,
            (New-Object System.Text.UTF8Encoding($false)))
        Write-Host "  + published as $storedName" -ForegroundColor Green
        Write-Host "  + QR + download page: $BaseUrl/download" -ForegroundColor Green
        Write-Host "Scan the QR there with a phone to install the app." -ForegroundColor Green
    } else {
        Step "Done. Next steps:"
        Write-Host ("  run on device : " + ".\deploy\fix-mobile.ps1 -Run") -ForegroundColor Green
        Write-Host ("  build APK     : " + ".\deploy\fix-mobile.ps1 -Build") -ForegroundColor Green
        Write-Host ("  server address is baked in via -BaseUrl (current: $BaseUrl)") -ForegroundColor Green
    }
} finally {
    Pop-Location
}
