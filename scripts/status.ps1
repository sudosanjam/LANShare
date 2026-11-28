<#
.SYNOPSIS
    LANShare Operational Status Inspector.
.DESCRIPTION
    Checks whether LANShare is running, displays connection URLs, active devices, and storage stats.
#>

[CmdletBinding()]
param()

$ProjectRoot = (Resolve-Path "$PSScriptRoot\..").Path
$PidFile = Join-Path $ProjectRoot "data\lanshare.pid"
$ConfigFile = Join-Path $ProjectRoot "config\config.json"

$Port = 8080
if (Test-Path $ConfigFile) {
    try {
        $c = Get-Content $ConfigFile -Raw | ConvertFrom-Json
        if ($c.port) { $Port = [int]$c.port }
    } catch {}
}

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "                      LANShare STATUS                       " -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

$targetPid = $null
if (Test-Path $PidFile) {
    try {
        $targetPid = [int](Get-Content $PidFile -Raw).Trim()
    } catch {}
}

$IsRunning = $false
$StatusData = $null

if ($targetPid) {
    $proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
    if ($proc) {
        try {
            $StatusData = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/status" -TimeoutSec 2 -ErrorAction Stop
            if ($StatusData.status -eq "online") {
                $IsRunning = $true
            }
        } catch {}
    }
}

if ($IsRunning) {
    Write-Host "`nState:  " -NoNewline
    Write-Host "ONLINE" -ForegroundColor Green
    Write-Host "PID:    $targetPid"
    Write-Host "Uptime: $($StatusData.uptime_seconds) seconds"
    Write-Host "`nLocal:"
    Write-Host "$($StatusData.local_url)" -ForegroundColor Cyan
    Write-Host "`nLAN:"
    Write-Host "$($StatusData.lan_url)" -ForegroundColor Cyan
    Write-Host "`nConnected devices: $($StatusData.device_count)"
    
    if ($StatusData.storage) {
        $st = $StatusData.storage
        $totalMb = [math]::Round($st.total_bytes / 1MB, 2)
        Write-Host "Storage usage:     $totalMb MB ($($st.text_count) notes, $($st.image_count) images, $($st.file_count) files)"
    }
} else {
    Write-Host "`nState:  " -NoNewline
    Write-Host "OFFLINE" -ForegroundColor Red
    if ($targetPid) {
        Write-Host "Stale PID file detected ($targetPid)." -ForegroundColor Yellow
    }
    Write-Host "`nTo start LANShare, run:"
    Write-Host "  LANShare.exe (or .\scripts\lanshare.ps1 start)" -ForegroundColor Cyan
}

Write-Host ""
