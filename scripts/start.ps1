<#
.SYNOPSIS
    LANShare Single-Command Background Process Launcher.
.DESCRIPTION
    Launches LANShare as a detached background process on Windows,
    enforcing single-instance protection, PID tracking, and LAN IP detection.
#>

[CmdletBinding()]
param(
    [switch]$OpenBrowser,
    [int]$Port = 0
)

$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path "$PSScriptRoot\..").Path
Set-Location $ProjectRoot

# Helper: Find Python executable in candidate venvs
function Get-VenvPython {
    $compName = ($env:COMPUTERNAME -replace '[^a-zA-Z0-9_-]', '').ToLower()
    $candidates = @(
        (Join-Path "$ProjectRoot" ".venv-$compName\Scripts\python.exe"),
        (Join-Path "$ProjectRoot" ".venv\Scripts\python.exe"),
        (Join-Path "$ProjectRoot" ".venv-gaming\Scripts\python.exe"),
        (Join-Path "$ProjectRoot" ".venv-work\Scripts\python.exe")
    )

    # Also search any .venv* folder in project root
    $otherVenvs = Get-ChildItem -Path "$ProjectRoot" -Directory -Filter ".venv*" -ErrorAction SilentlyContinue
    if ($otherVenvs) {
        foreach ($ov in $otherVenvs) {
            $p = Join-Path "$($ov.FullName)" "Scripts\python.exe"
            if ($candidates -notcontains $p) {
                $candidates += $p
            }
        }
    }

    foreach ($cand in $candidates) {
        if (Test-Path "$cand") {
            $test = & "$cand" -c "import sys; print('ok')" 2>$null
            if ($test -eq "ok") {
                return "$cand"
            }
        }
    }
    return $null
}

$PythonExe = Get-VenvPython

if (-not $PythonExe) {
    Write-Host "[!] Virtual environment not found. Running setup..." -ForegroundColor Yellow
    $InstallScript = Join-Path $PSScriptRoot "install.ps1"
    & powershell -NoProfile -ExecutionPolicy Bypass -File $InstallScript
    $PythonExe = Get-VenvPython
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
$ConfigFile = Join-Path $ProjectRoot "config\config.json"
$LogFile = Join-Path $LogsDir "server.log"
$ErrLogFile = Join-Path $LogsDir "server_err.log"

# Read configured port
$ConfiguredPort = 8080
$ConfigAutoOpen = $false
if (Test-Path $ConfigFile) {
    try {
        $configObj = Get-Content $ConfigFile -Raw | ConvertFrom-Json
        if ($configObj.port) { $ConfiguredPort = [int]$configObj.port }
        if ($configObj.auto_open_browser) { $ConfigAutoOpen = [bool]$configObj.auto_open_browser }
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
                Write-Host "`nLocal:`n$($statusRes.local_url)"
                Write-Host "`nLAN:`n$($statusRes.lan_url)"
                Write-Host "`nPID:`n$existingPid`n"
                
                if ($OpenBrowser -or $ConfigAutoOpen) {
                    Start-Process $statusRes.local_url
                }
                exit 0
            } catch {
                # Process exists but port not responding, could be another app with same PID or stuck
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
if ($OpenBrowser -or $ConfigAutoOpen) { $ServerArgs += " --open-browser" }
if ($Port -gt 0) { $ServerArgs += " --port $Port" }

$CommandLine = "`"$PythonExe`" $ServerArgs"
$ProcessResult = $null

try {
    $ProcessResult = Invoke-CimMethod -ClassName Win32_Process `
                                      -MethodName Create `
                                      -Arguments @{
                                          CommandLine = $CommandLine
                                          CurrentDirectory = "$ProjectRoot"
                                      } -ErrorAction Stop
} catch {
    # Fallback to Start-Process if WMI is unavailable
    $proc = Start-Process -FilePath "$PythonExe" `
                          -ArgumentList "$ServerArgs" `
                          -WorkingDirectory "$ProjectRoot" `
                          -WindowStyle Hidden `
                          -PassThru
}

# Wait up to 5 seconds for server to be responsive
$IsOnline = $false
$ActivePid = if ($ProcessResult) { $ProcessResult.ProcessId } elseif ($proc) { $proc.Id } else { 0 }

for ($i = 0; $i -lt 10; $i++) {
    Start-Sleep -Milliseconds 500
    if (Test-Path "$PidFile") {
        try {
            $val = (Get-Content "$PidFile" -Raw).Trim()
            if ($val) { $ActivePid = [int]$val }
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
    Write-Host "[ERROR] LANShare process failed to respond within timeout. Check logs\server.log." -ForegroundColor Red
    exit 1
}

$LocalUrl = "http://127.0.0.1:$ConfiguredPort"
$LanUrl = "http://${LanIp}:$ConfiguredPort"

Write-Host "`nLANShare started." -ForegroundColor Green
Write-Host "`nLocal:`n$LocalUrl"
Write-Host "`nLAN:`n$LanUrl"
Write-Host "`nPID:`n$ActivePid`n"

if ($OpenBrowser -or $ConfigAutoOpen) {
    Start-Process $LocalUrl
}

exit 0
