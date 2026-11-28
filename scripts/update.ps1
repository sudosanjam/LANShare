<#
.SYNOPSIS
    LANShare Self-Updater Script.
.DESCRIPTION
    Scans GitHub for new versions, pulls code updates (via Git or ZIP download),
    updates virtual environment dependencies, updates SQLite schema,
    recompiles native launchers with application icon, and relaunches LANShare.
#>

[CmdletBinding()]
param(
    [switch]$CheckOnly,
    [switch]$Force,
    [switch]$NoRelaunch
)

$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path "$PSScriptRoot\..").Path
Set-Location $ProjectRoot

# Automatically unblock files
Get-ChildItem -Path $ProjectRoot -Recurse -Include *.ps1,*.bat,*.exe -ErrorAction SilentlyContinue | ForEach-Object {
    Unblock-File $_.FullName -ErrorAction SilentlyContinue
}

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "                 LANShare Software Updater                  " -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Location: $ProjectRoot`n"

# Helper: Find Python executable in candidate venvs
function Get-VenvPython {
    $compName = ($env:COMPUTERNAME -replace '[^a-zA-Z0-9_-]', '').ToLower()
    $candidateDirs = @(
        (Join-Path "$ProjectRoot" ".venv-$compName"),
        (Join-Path "$ProjectRoot" ".venv"),
        (Join-Path "$ProjectRoot" ".venv-gaming"),
        (Join-Path "$ProjectRoot" ".venv-work")
    )
    $otherVenvs = Get-ChildItem -Path "$ProjectRoot" -Directory -Filter ".venv*" -ErrorAction SilentlyContinue
    if ($otherVenvs) {
        foreach ($ov in $otherVenvs) {
            if ($candidateDirs -notcontains $ov.FullName) { $candidateDirs += $ov.FullName }
        }
    }
    foreach ($dir in $candidateDirs) {
        $p = Join-Path $dir "Scripts\python.exe"
        if (Test-Path "$p") {
            $test = & "$p" -c "import sys; print('ok')" 2>$null
            if ($test -eq "ok") { return "$p" }
        }
    }
    return $null
}

# Helper: Stop running server gracefully
function Stop-RunningServer {
    $pidFile = Join-Path $ProjectRoot "data\lanshare.pid"
    if (Test-Path $pidFile) {
        try {
            $existingPid = [int](Get-Content $pidFile -Raw).Trim()
            if ($existingPid) {
                $proc = Get-Process -Id $existingPid -ErrorAction SilentlyContinue
                if ($proc) {
                    Write-Host "Stopping running LANShare instance (PID $existingPid)..." -ForegroundColor Yellow
                    Stop-Process -Id $existingPid -Force -ErrorAction SilentlyContinue
                    Start-Sleep -Milliseconds 800
                }
            }
        } catch {}
        Remove-Item -Path $pidFile -Force -ErrorAction SilentlyContinue
    }
}

$isGitRepo = Test-Path (Join-Path $ProjectRoot ".git")
$hasGitCli = $null -ne (Get-Command "git" -ErrorAction SilentlyContinue)
$updateAvailable = $false
$updateMethod = "none"

Write-Host "[1/4] Checking GitHub for new updates..." -ForegroundColor Yellow

if ($isGitRepo -and $hasGitCli) {
    $updateMethod = "git"
    try {
        & git fetch origin 2>&1 | Out-Null
        $localCommit = (& git rev-parse HEAD).Trim()
        $remoteCommit = (& git rev-parse "@{u}").Trim()

        if ($localCommit -ne $remoteCommit) {
            $updateAvailable = $true
            $logDiff = (& git log -1 --pretty=format:"%h - %s" "@{u}").Trim()
            Write-Host "New update found on GitHub:" -ForegroundColor Green
            Write-Host "  Latest Commit: $logDiff`n" -ForegroundColor Cyan
        } else {
            Write-Host "LANShare is already up to date with GitHub (commit $(($localCommit.Substring(0,7))))." -ForegroundColor Green
        }
    } catch {
        Write-Host "[WARNING] Git remote check encountered: $_" -ForegroundColor Yellow
    }
} else {
    $updateMethod = "zip"
    Write-Host "Operating in standalone release mode. Checking GitHub repository..." -ForegroundColor Gray
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 -bor [Net.SecurityProtocolType]::Tls13
        $apiUrl = "https://api.github.com/repos/sudosanjam/LANShare/releases/latest"
        $wc = New-Object Net.WebClient
        $wc.Headers.Add("User-Agent", "LANShare-Updater")
        $resp = $wc.DownloadString($apiUrl)
        $json = $resp | ConvertFrom-Json
        $remoteTag = $json.tag_name

        $localVer = "1.0.0"
        $initPy = Join-Path $ProjectRoot "server\__init__.py"
        if (Test-Path $initPy) {
            $m = Select-String -Path $initPy -Pattern '__version__\s*=\s*["'']([^"'']+)["'']'
            if ($m.Matches.Count -gt 0) { $localVer = $m.Matches[0].Groups[1].Value }
        }

        $cleanRemote = $remoteTag.TrimStart('v', 'V')
        $cleanLocal = $localVer.TrimStart('v', 'V')
        if ($cleanRemote -ne $cleanLocal) {
            Write-Host "Latest GitHub Release: $remoteTag (Installed: v$localVer)" -ForegroundColor Cyan
            $updateAvailable = $true
        } else {
            Write-Host "LANShare is already on the latest release (v$localVer)." -ForegroundColor Green
            $updateAvailable = $false
        }
    } catch {
        Write-Host "GitHub release check: $_" -ForegroundColor Gray
    }
}

if ($CheckOnly) {
    if ($updateAvailable) {
        Write-Host "`nUpdate is available to install." -ForegroundColor Green
        exit 0
    } else {
        Write-Host "`nNo updates pending." -ForegroundColor Gray
        exit 0
    }
}

if (-not $updateAvailable -and -not $Force) {
    Write-Host "`n============================================================" -ForegroundColor Green
    Write-Host "        LANShare is already on the latest version!          " -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "If you wish to force re-install dependencies and rebuild launchers:"
    Write-Host "  .\scripts\update.ps1 -Force`n" -ForegroundColor Cyan
    exit 0
}

# Perform Update
Write-Host "`n[2/4] Applying software update..." -ForegroundColor Yellow
Stop-RunningServer

if ($updateMethod -eq "git") {
    try {
        & git pull --ff-only origin main
        if ($LASTEXITCODE -ne 0) {
            Write-Host "Fast-forward pull failed, trying standard merge pull..." -ForegroundColor Yellow
            & git pull origin main
        }
        Write-Host "Code updated successfully via Git." -ForegroundColor Green
    } catch {
        Write-Host "[ERROR] Failed to update code via Git: $_" -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "Downloading latest repository zip from GitHub..." -ForegroundColor Cyan
    $zipUrl = "https://github.com/sudosanjam/LANShare/archive/refs/heads/main.zip"
    $tempZip = Join-Path $env:TEMP "LANShare-latest.zip"
    $tempExtract = Join-Path $env:TEMP "LANShare-extract-$([Guid]::NewGuid().ToString().Substring(0,8))"

    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 -bor [Net.SecurityProtocolType]::Tls13
        Invoke-WebRequest -Uri $zipUrl -OutFile $tempZip -UseBasicParsing
        Expand-Archive -Path $tempZip -DestinationPath $tempExtract -Force
        
        $innerFolder = Get-ChildItem -Path $tempExtract -Directory | Select-Object -First 1
        $sourceDir = if ($innerFolder) { $innerFolder.FullName } else { $tempExtract }

        # Copy updated files preserving data, storage, config, and venvs
        $excludeItems = @("data", "storage", "config", ".venv*", "logs")
        Get-ChildItem -Path $sourceDir | ForEach-Object {
            $name = $_.Name
            $isExcluded = $false
            foreach ($ex in $excludeItems) {
                if ($name -like $ex) { $isExcluded = $true; break }
            }
            if (-not $isExcluded) {
                Copy-Item -Path $_.FullName -Destination $ProjectRoot -Recurse -Force
            }
        }

        Remove-Item -Path $tempZip -Force -ErrorAction SilentlyContinue
        Remove-Item -Path $tempExtract -Recurse -Force -ErrorAction SilentlyContinue
        Write-Host "Code updated successfully from GitHub archive." -ForegroundColor Green
    } catch {
        Write-Host "[ERROR] Failed to download or extract update: $_" -ForegroundColor Red
        exit 1
    }
}

# Step 3: Update dependencies & Database Schema
Write-Host "`n[3/4] Updating dependencies and database schema..." -ForegroundColor Yellow
$VenvPython = Get-VenvPython
if ($VenvPython) {
    $reqFile = Join-Path $PSScriptRoot "requirements.txt"
    if (-not (Test-Path $reqFile)) { $reqFile = Join-Path $ProjectRoot "requirements.txt" }
    if (Test-Path $reqFile) {
        Write-Host "Refreshing Python packages..."
        & "$VenvPython" -m pip install --quiet --upgrade -r $reqFile
    }
    Write-Host "Migrating SQLite database schema..."
    & "$VenvPython" -c "from server.database import init_db; init_db(); print('Database schema up to date.')"
} else {
    Write-Host "[WARNING] Python virtual environment not found. Run Setup.exe to configure." -ForegroundColor Yellow
}

# Step 4: Recompile Native Launchers with Icon
Write-Host "`n[4/4] Refreshing native executable launchers & shortcuts..." -ForegroundColor Yellow
$cscCandidate = @(
    "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe",
    "C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"
)
$cscPath = $null
foreach ($c in $cscCandidate) {
    if (Test-Path $c) { $cscPath = $c; break }
}

$IconFile = Join-Path $ProjectRoot "assets\icon.ico"
$SetupIcon = if (Test-Path (Join-Path $ProjectRoot "assets\setup.ico")) { Join-Path $ProjectRoot "assets\setup.ico" } else { $IconFile }
$UpdateIcon = if (Test-Path (Join-Path $ProjectRoot "assets\update.ico")) { Join-Path $ProjectRoot "assets\update.ico" } else { $IconFile }
if ($cscPath -and (Test-Path $IconFile)) {
    $setupCs = Join-Path $PSScriptRoot "SetupLauncher.cs"
    $appCs = Join-Path $PSScriptRoot "AppLauncher.cs"
    $updateCs = Join-Path $PSScriptRoot "UpdateLauncher.cs"

    if (Test-Path $setupCs) {
        & "$cscPath" /nologo /target:winexe /win32icon:"$SetupIcon" /out:(Join-Path $ProjectRoot "Setup.exe") "$setupCs" 2>$null
    }
    if (Test-Path $appCs) {
        & "$cscPath" /nologo /target:winexe /win32icon:"$IconFile" /out:(Join-Path $ProjectRoot "LANShare.exe") "$appCs" 2>$null
    }
    if (Test-Path $updateCs) {
        & "$cscPath" /nologo /target:winexe /win32icon:"$UpdateIcon" /out:(Join-Path $ProjectRoot "Update.exe") "$updateCs" 2>$null
    }
    Write-Host "Native launchers compiled with embedded icons." -ForegroundColor Green
}

Write-Host "`n============================================================" -ForegroundColor Green
Write-Host "              LANShare Update Completed!                    " -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green

if (-not $NoRelaunch) {
    Write-Host "`nRelaunching LANShare..." -ForegroundColor Cyan
    $startScript = Join-Path $PSScriptRoot "start.ps1"
    & powershell -NoProfile -ExecutionPolicy Bypass -File $startScript -OpenBrowser
}

