# Mafiaparsa mobile bootstrap — prepares the Android project and fixes the
# classic "app cannot reach the server" error on Android 9+:
#   * release APK has no INTERNET permission by default
#   * cleartext (http://) traffic is blocked unless usesCleartextTraffic=true
#
# Usage (from C:\mafiaparsa):
#   .\deploy\fix-mobile.ps1                          # prepare + fix manifest
#   .\deploy\fix-mobile.ps1 -Build                   # + build release APK
#   .\deploy\fix-mobile.ps1 -Run                     # + run on a device
#   .\deploy\fix-mobile.ps1 -BaseUrl http://192.168.1.10:8030 -Run
#   .\deploy\fix-mobile.ps1 -InstallPrereqs          # auto-install Flutter + JDK17 + Android SDK
#   .\deploy\fix-mobile.ps1 -InstallPrereqs -GradleMirror -Build   # with mirrors (IR-friendly)
#
# No-Flutter alternative: the GitHub Actions workflow ".github/workflows/build-apk.yml"
# builds the APK on GitHub — no local SDK needed. APK lands in the apk-latest release.

param(
    [string]$BaseUrl = "http://130.185.73.157:8030",
    [string]$AppVersion = "1.0.0",
    [string]$Notes = "",
    [switch]$Build,
    [switch]$Run,
    [switch]$InstallPrereqs,
    [switch]$GradleMirror
)

$ErrorActionPreference = "Stop"
$FlutterVer = "3.27.4"

function Step($msg) { Write-Host ""
    Write-Host $msg -ForegroundColor Cyan }

function Add-Path([string]$dir) {
    if (-not ($env:Path -like "*$dir*")) { $env:Path = "$dir;$env:Path" }
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if ($userPath -notlike "*$dir*") {
        [Environment]::SetEnvironmentVariable("Path", "$dir;$userPath", "User")
    }
}

function Get-File([string]$url, [string]$out) {
    Write-Host "  downloading $url" -ForegroundColor DarkGray
    if (Get-Command curl.exe -ErrorAction SilentlyContinue) {
        curl.exe -sSL --retry 3 --retry-delay 2 -o $out $url
    } else {
        Invoke-WebRequest -Uri $url -OutFile $out -UseBasicParsing
    }
    if (-not (Test-Path $out) -or (Get-Item $out).Length -lt 1000000) {
        throw "download failed or file too small: $url"
    }
}

function Install-FlutterSdk {
    $dest = "C:\flutter"
    if (Test-Path (Join-Path $dest "bin\flutter.bat")) {
        Add-Path (Join-Path $dest "bin")
        Write-Host "  Flutter SDK already present at $dest" -ForegroundColor Green
        return
    }
    $zip = "C:\flutter-sdk.zip"
    $urls = @(
        "https://storage.googleapis.com/flutter_infra_release/releases/stable/windows/flutter_windows_$FlutterVer-stable.zip",
        "https://storage.flutter-io.cn/flutter_infra_release/releases/stable/windows/flutter_windows_$FlutterVer-stable.zip"
    )
    $ok = $false
    foreach ($u in $urls) {
        try { Get-File $u $zip; $ok = $true; break }
        catch { Write-Warning "  download failed from $u - trying next mirror ..." }
    }
    if (-not $ok) { throw "could not download Flutter SDK from any mirror." }
    if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
    Write-Host "  extracting to $dest (a few minutes) ..." -ForegroundColor DarkGray
    Expand-Archive -Path $zip -DestinationPath "C:\" -Force
    Remove-Item $zip -Force
    Add-Path (Join-Path $dest "bin")
    # اگر گوگل فیلتر است، مخزن پکیج‌ها هم از میرور خوانده شود
    foreach ($kv in @(
        @{ k = "FLUTTER_STORAGE_BASE_URL"; v = "https://storage.flutter-io.cn" },
        @{ k = "PUB_HOSTED_URL";            v = "https://pub.flutter-io.cn" }
    )) {
        [Environment]::SetEnvironmentVariable($kv.k, $kv.v, "User")
        Set-Item -Path ("env:" + $kv.k) -Value $kv.v
    }
    Write-Host "  + Flutter $FlutterVer installed at $dest (PATH updated; pub mirror set)" -ForegroundColor Green
}

function Install-Jdk17 {
    if ($env:JAVA_HOME -and (Test-Path (Join-Path $env:JAVA_HOME "bin\java.exe"))) {
        Write-Host "  JDK already present: $env:JAVA_HOME" -ForegroundColor Green
        return
    }
    $dest = "C:\jdk-17"
    if (-not (Test-Path (Join-Path $dest "bin\java.exe"))) {
        $zip = "C:\jdk17.zip"
        Get-File "https://aka.ms/download-jdk/microsoft-jdk-17-windows-x64.zip" $zip
        $tmp = "C:\jdk17-extract"
        if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
        Expand-Archive -Path $zip -DestinationPath $tmp -Force
        Remove-Item $zip -Force
        $inner = Get-ChildItem $tmp -Directory | Select-Object -First 1
        if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
        Move-Item $inner.FullName $dest
        Remove-Item $tmp -Recurse -Force
    }
    [Environment]::SetEnvironmentVariable("JAVA_HOME", $dest, "User")
    $env:JAVA_HOME = $dest
    Add-Path (Join-Path $dest "bin")
    Write-Host "  + JDK 17 installed at $dest" -ForegroundColor Green
}

function Install-AndroidSdk {
    $sdk = "C:\android-sdk"
    $tools = Join-Path $sdk "cmdline-tools\latest\bin\sdkmanager.bat"
    if (-not (Test-Path $tools)) {
        $zip = "C:\cmdtools.zip"
        Get-File "https://dl.google.com/android/repository/commandlinetools-win-11076708_latest.zip" $zip
        $tmp = "C:\cmdtools-extract"
        if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
        Expand-Archive -Path $zip -DestinationPath $tmp -Force
        Remove-Item $zip -Force
        New-Item -ItemType Directory -Force -Path (Join-Path $sdk "cmdline-tools\latest") | Out-Null
        Move-Item (Join-Path $tmp "*") (Join-Path $sdk "cmdline-tools\latest")
        Remove-Item $tmp -Recurse -Force
    }
    Write-Host "  accepting Android licenses ..." -ForegroundColor DarkGray
    $yes = (("y`r`n") * 60)
    $yes | & $tools --sdk_root=$sdk --licenses | Out-Null
    & $tools --sdk_root=$sdk "platform-tools" "platforms;android-34" "platforms;android-35" "build-tools;34.0.0" "build-tools;35.0.0"
    if ($LASTEXITCODE -ne 0) { Write-Error "sdkmanager failed."; exit 1 }
    flutter config --android-sdk $sdk | Out-Null
    Write-Host "  + Android SDK installed at $sdk" -ForegroundColor Green
}

$RepoRoot = Split-Path -Parent $PSScriptRoot
$MobileDir = Join-Path $RepoRoot "mobile"

# ------------------------------------------- step 0: prereqs (optional) ------
$hasFlutter = $null -ne (Get-Command flutter -ErrorAction SilentlyContinue)
if (-not $hasFlutter -and $InstallPrereqs) {
    Step "Step 0: installing prerequisites (Flutter $FlutterVer + JDK 17 + Android SDK) ..."
    Install-FlutterSdk
    Install-Jdk17
    $hasFlutter = $null -ne (Get-Command flutter -ErrorAction SilentlyContinue)
} elseif (-not $hasFlutter) {
    Step "Step 0: Flutter SDK is NOT installed"
    Write-Error (@"
Flutter not found. Two ways to fix this:
  1) Easiest, nothing to install: use GitHub Actions - push mobile/ changes and the
     APK is built automatically and published as the 'apk-latest' release
     (.github/workflows/build-apk.yml). Then upload the APK on the /download page.
  2) Local build: run  .\deploy\fix-mobile.ps1 -InstallPrereqs
     (auto-installs Flutter $FlutterVer + JDK 17 + Android SDK on C:\, ~4 GB download;
      in Iran add -GradleMirror if gradle download fails)
"@)
    exit 1
}

if ($Build -and -not $env:JAVA_HOME -and $InstallPrereqs) { Install-Jdk17 }
if ($Build -and -not (Test-Path "C:\android-sdk\cmdline-tools\latest\bin\sdkmanager.bat") -and $InstallPrereqs -and -not $hasFlutter) {
    Install-AndroidSdk
}

# ------------------------------------------------------------ step 1: flutter --
Step "Step 1: checking Flutter ..."
try {
    flutter --version | Select-Object -First 1 | Write-Host
} catch {
    Write-Error "Flutter is still not available. Run .\deploy\fix-mobile.ps1 -InstallPrereqs first."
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

    # ----------------------------------- step 3b: optional gradle mirror -----
    if ($GradleMirror) {
        $wrapper = Join-Path $MobileDir "android\gradle\wrapper\gradle-wrapper.properties"
        if (Test-Path $wrapper) {
            $w = [System.IO.File]::ReadAllText($wrapper)
            $w = $w -replace "https\\://services\.gradle\.org/distributions/",
                             "https\\://mirrors.cloud.tencent.com/gradle/"
            [System.IO.File]::WriteAllText($wrapper, $w, (New-Object System.Text.UTF8Encoding($false)))
            Write-Host "  gradle distribution switched to Tencent mirror." -ForegroundColor Green
        }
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
        Write-Host ("  no Flutter?   : " + ".\deploy\fix-mobile.ps1 -InstallPrereqs  (or use the GitHub Actions APK)") -ForegroundColor Green
        Write-Host ("  server address is baked in via -BaseUrl (current: $BaseUrl)") -ForegroundColor Green
    }
} finally {
    Pop-Location
}
