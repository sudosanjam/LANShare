<#
.SYNOPSIS
    LANShare Process Termination Utility.
.DESCRIPTION
    Safely stops the running LANShare background process and removes the PID lock.
#>

[CmdletBinding()]
param()

$ProjectRoot = (Resolve-Path "$PSScriptRoot\..").Path
$PidFile = Join-Path $ProjectRoot "data\lanshare.pid"

if (-not (Test-Path $PidFile)) {
    Write-Host "LANShare is not running (PID file not found)." -ForegroundColor Yellow
    exit 0
}

$targetPid = $null
try {
    $targetPid = [int](Get-Content $PidFile -Raw).Trim()
} catch {}

if (-not $targetPid) {
    Write-Host "Stale or empty PID file removed." -ForegroundColor Yellow
    Remove-Item -Path $PidFile -Force -ErrorAction SilentlyContinue
    exit 0
}

$proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue

if ($proc) {
    # Verify it is a python/pythonw/uvicorn process before terminating
    $procName = $proc.ProcessName.ToLower()
    if ($procName -like "*python*" -or $procName -like "*uvicorn*") {
        try {
            Stop-Process -Id $targetPid -Force -ErrorAction Stop
            Write-Host "LANShare stopped (PID $targetPid)." -ForegroundColor Green
        } catch {
            Write-Host "[ERROR] Failed to stop LANShare process $targetPid : $_" -ForegroundColor Red
        }
    } else {
        Write-Host "[WARNING] Process with PID $targetPid is '$procName' (not Python). Skipping kill to prevent terminating unrelated process." -ForegroundColor Red
    }
} else {
    Write-Host "LANShare process (PID $targetPid) was not running." -ForegroundColor Yellow
}

Remove-Item -Path $PidFile -Force -ErrorAction SilentlyContinue
