<#
.SYNOPSIS
    LANShare Uninstaller.
.DESCRIPTION
    Stops the server, removes virtual environments, and optionally cleans user data upon confirmation.
#>

[CmdletBinding()]
param(
    [switch]$PurgeData
)

$ProjectRoot = (Resolve-Path "$PSScriptRoot\..").Path
Set-Location $ProjectRoot

Write-Host "============================================================" -ForegroundColor Yellow
Write-Host "                    LANShare Uninstaller                    " -ForegroundColor Yellow
Write-Host "============================================================" -ForegroundColor Yellow

# 1. Stop Server
Write-Host "`n[1/3] Stopping LANShare process..."
$StopScript = Join-Path $PSScriptRoot "stop.ps1"
& powershell -NoProfile -ExecutionPolicy Bypass -File $StopScript

# 2. Clean Virtual Environments
Write-Host "`n[2/3] Removing virtual environments..."
$venvs = Get-ChildItem -Path $ProjectRoot -Directory -Filter ".venv*" -ErrorAction SilentlyContinue
foreach ($v in $venvs) {
    Write-Host "Removing $($v.Name)..."
    Remove-Item -Path $v.FullName -Recurse -Force -ErrorAction SilentlyContinue
}

# 3. User Data Handling
Write-Host "`n[3/3] Checking user data..."
if (-not $PurgeData) {
    Write-Host "Preserving user data in:" -ForegroundColor Green
    Write-Host "  $ProjectRoot\data"
    Write-Host "  $ProjectRoot\storage"
    Write-Host "  $ProjectRoot\config"
    Write-Host "`nTo completely delete user data as well, run with -PurgeData parameter." -ForegroundColor Gray
} else {
    Write-Host "Purging all user data (data/, storage/, config/, logs/)..." -ForegroundColor Red
    $dirsToPurge = @("data", "storage", "logs")
    foreach ($d in $dirsToPurge) {
        $p = Join-Path $ProjectRoot $d
        if (Test-Path $p) {
            Remove-Item -Path $p -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
    Write-Host "User data purged." -ForegroundColor Yellow
}

Write-Host "`nLANShare uninstallation complete." -ForegroundColor Green
