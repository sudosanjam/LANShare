<#
.SYNOPSIS
    LANShare Single-Command Background Process Launcher.
.DESCRIPTION
    Launches LANShare as a detached background process on Windows,
    enforcing single-instance protection, PID tracking, dynamic port fallback,
    and LAN IP detection.
#>

[CmdletBinding()]
param(
    [switch]$OpenBrowser,
    [int]$Port = 0
)

$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path "$PSScriptRoot\..").Path
Set-Location $ProjectRoot

# Automatically unblock scripts in project if marked by Windows
Get-ChildItem -Path $ProjectRoot -Recurse -Include *.ps1,*.bat -ErrorAction SilentlyContinue | ForEach-Object {
    Unblock-File $_.FullName -ErrorAction SilentlyContinue
}

# Helper: Find Python / Pythonw executable in candidate venvs
function Get-VenvPython {
    param([switch]$Windowless)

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
            if ($candidateDirs -notcontains $ov.FullName) {
                $candidateDirs += $ov.FullName
            }
        }
    }

    $exeName = if ($Windowless) { "pythonw.exe" } else { "python.exe" }

    foreach ($dir in $candidateDirs) {
        $cand = Join-Path $dir "Scripts\$exeName"
        if (Test-Path "$cand") {
            # Test interpreter validity
            $consolePython = Join-Path $dir "Scripts\python.exe"
            if (Test-Path $consolePython) {
                $test = & "$consolePython" -c "import sys; print('ok')" 2>$null
                if ($test -eq "ok") {
                    return "$cand"
                }
            }
        }
    }
    return $null
}

$PythonExe = Get-VenvPython
$PythonwExe = Get-VenvPython -Windowless
if (-not $PythonwExe) { $PythonwExe = $PythonExe }

if (-not $PythonExe) {
    Write-Host "[!] Virtual environment not found. Running setup..." -ForegroundColor Yellow
    $InstallScript = Join-Path $PSScriptRoot "install.ps1"
    & powershell -NoProfile -ExecutionPolicy Bypass -File $InstallScript
    $PythonExe = Get-VenvPython
    $PythonwExe = Get-VenvPython -Windowless
    if (-not $PythonwExe) { $PythonwExe = $PythonExe }
    if (-not $PythonExe) {
        Write-Host "[ERROR] Could not find Python environment after setup." -ForegroundColor Red
        exit 1
    }
}

# Ensure data and logs directories
$DataDir = Join-Path $ProjectRoot "data"
$LogsDir = Join-Path $ProjectRoot "logs"
if (-not (Test-Path $DataDir)) { New-Item -ItemType Directory -Path $DataDir -Force | Out-Null }
if (-not (Test-Path $LogsDir)) { New-Item -ItemType Directory -Path $LogsDir -Force | Out-Null }

$PidFile = Join-Path $DataDir "lanshare.pid"
$ActivePortFile = Join-Path $DataDir "lanshare.port"
$ConfigFile = Join-Path $ProjectRoot "config\config.json"
$LogFile = Join-Path $LogsDir "server.log"

# Read configured or active port
$ConfiguredPort = 8080
$ConfigAutoOpen = $true
if (Test-Path $ConfigFile) {
    try {
        $configObj = Get-Content $ConfigFile -Raw | ConvertFrom-Json
        if ($configObj.port) { $ConfiguredPort = [int]$configObj.port }
        if ($null -ne $configObj.auto_open_browser) { $ConfigAutoOpen = [bool]$configObj.auto_open_browser }
    } catch {}
}
if (Test-Path $ActivePortFile) {
    try {
        $p = [int](Get-Content $ActivePortFile -Raw).Trim()
        if ($p -gt 0) { $ConfiguredPort = $p }
    } catch {}
}
if ($Port -gt 0) { $ConfiguredPort = $Port }

# Check single-instance: Is LANShare already running?
if (Test-Path $PidFile) {
    $existingPid = $null
    try {
        $existingPid = [int](Get-Content $PidFile -Raw).Trim()
    } catch {}

    if ($existingPid) {
        $proc = Get-Process -Id $existingPid -ErrorAction SilentlyContinue
        if ($proc) {
            # Test if health endpoint responds
            try {
                $statusRes = Invoke-RestMethod -Uri "http://127.0.0.1:$ConfiguredPort/api/status" -TimeoutSec 2 -ErrorAction Stop
                Write-Host "`nLANShare is already running." -ForegroundColor Yellow
                Write-Host "Local URL:   $($statusRes.local_url)" -ForegroundColor Cyan
                Write-Host "LAN URL:     $($statusRes.lan_url)" -ForegroundColor Cyan
                Write-Host "Process PID: $existingPid`n" -ForegroundColor Gray
                
                if ($OpenBrowser -or $ConfigAutoOpen) {
                    Start-Process $statusRes.local_url
                }
                exit 0
            } catch {
                # Process exists but port not responding, could be another app or stale PID
            }
        }
        # Stale PID file
        Remove-Item -Path $PidFile -Force -ErrorAction SilentlyContinue
    }
}

# Detect LAN IP
$LanScript = Join-Path $PSScriptRoot "detect-ip.ps1"
$LanIp = & powershell -NoProfile -ExecutionPolicy Bypass -File $LanScript
if (-not $LanIp) { $LanIp = "127.0.0.1" }

# Launch detached background process using Win32_Process (survives shell closing and job objects)
$ServerArgs = "-m server.main"
if ($Port -gt 0) { $ServerArgs += " --port $Port" }

# Target interpreter: pythonw.exe creates zero console window
$TargetLauncher = if ($PythonwExe -and (Test-Path $PythonwExe)) { $PythonwExe } else { $PythonExe }
$CommandLine = "`"$TargetLauncher`" $ServerArgs"
$ProcessResult = $null
$proc = $null

try {
    $ProcessResult = Invoke-CimMethod -ClassName Win32_Process `
                                      -MethodName Create `
                                      -Arguments @{
                                          CommandLine = $CommandLine
                                          CurrentDirectory = "$ProjectRoot"
                                      } -ErrorAction Stop
} catch {
    try {
        $proc = Start-Process -FilePath "$TargetLauncher" `
                              -ArgumentList "$ServerArgs" `
                              -WorkingDirectory "$ProjectRoot" `
                              -WindowStyle Hidden `
                              -PassThru
    } catch {
        Write-Host "[ERROR] Failed to start background process: $_" -ForegroundColor Red
        exit 1
    }
}

# Wait up to 15 seconds for server to initialize and respond to health check
$IsOnline = $false
$ActivePid = if ($ProcessResult -and $ProcessResult.ProcessId) { $ProcessResult.ProcessId } elseif ($proc) { $proc.Id } else { 0 }

for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 500
    
    if (Test-Path "$PidFile") {
        try {
            $val = (Get-Content "$PidFile" -Raw).Trim()
            if ($val) { $ActivePid = [int]$val }
        } catch {}
    }
    if (Test-Path "$ActivePortFile") {
        try {
            $p = [int](Get-Content "$ActivePortFile" -Raw).Trim()
            if ($p -gt 0) { $ConfiguredPort = $p }
        } catch {}
    }

    try {
        $check = Invoke-RestMethod -Uri "http://127.0.0.1:$ConfiguredPort/api/status" -TimeoutSec 1 -ErrorAction Stop
        if ($check.status -eq "online") {
            $IsOnline = $true
            break
        }
    } catch {}
}

if (-not $IsOnline) {
    Write-Host "`n[ERROR] LANShare server did not respond within 15 seconds." -ForegroundColor Red
    if (Test-Path "$LogFile") {
        Write-Host "Recent server log output:" -ForegroundColor Yellow
        Get-Content "$LogFile" -Tail 15 | ForEach-Object { Write-Host "  $_" -ForegroundColor Gray }
    }
    Write-Host "`nPlease review logs\server.log for more details." -ForegroundColor Yellow
    exit 1
}

$LocalUrl = "http://127.0.0.1:$ConfiguredPort"
$LanUrl = "http://${LanIp}:$ConfiguredPort"

Write-Host "============================================================" -ForegroundColor Green
Write-Host "               LANShare Started Successfully!               " -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green
Write-Host "Local URL:   $LocalUrl" -ForegroundColor Cyan
Write-Host "LAN URL:     $LanUrl" -ForegroundColor Cyan
Write-Host "Process PID: $ActivePid" -ForegroundColor Gray
Write-Host "System Tray: Active (Check Windows notification area)" -ForegroundColor Gray
Write-Host "============================================================`n" -ForegroundColor Green

if ($OpenBrowser -or $ConfigAutoOpen) {
    Write-Host "Opening web browser at $LocalUrl..." -ForegroundColor Yellow
    Start-Process $LocalUrl
}

exit 0
