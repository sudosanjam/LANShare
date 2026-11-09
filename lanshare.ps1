<#
.SYNOPSIS
    LANShare Unified Command Line Interface.
.DESCRIPTION
    Provides commands: setup, start, stop, status, restart, firewall, uninstall.
.EXAMPLE
    .\lanshare.ps1 start
    .\lanshare.ps1 status
    .\lanshare.ps1 stop
    .\lanshare.ps1 restart
#>

[CmdletBinding()]
param(
    [Parameter(Position=0)]
    [ValidateSet("setup", "start", "stop", "status", "restart", "update", "firewall", "purge", "uninstall", "help")]
    [string]$Command = "help",

    [switch]$OpenBrowser,
    [int]$Port = 0,
    [switch]$PurgeData,
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
$ScriptsDir = Join-Path $ProjectRoot "scripts"

# Automatically unblock scripts in project if marked by Windows
Get-ChildItem -Path $ProjectRoot -Recurse -Include *.ps1,*.bat -ErrorAction SilentlyContinue | ForEach-Object {
    Unblock-File $_.FullName -ErrorAction SilentlyContinue
}

# Ensure CurrentUser can run scripts without error
try {
    $curPolicy = Get-ExecutionPolicy -Scope CurrentUser
    if ($curPolicy -eq "Undefined" -or $curPolicy -eq "Restricted") {
        Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force -ErrorAction SilentlyContinue
    }
} catch {}

function Show-Help {
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host "                LANShare CLI Management Tool                " -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host "Usage: .\lanshare.ps1 <command> [options]`n"
    Write-Host "Commands:" -ForegroundColor Yellow
    Write-Host "  setup      - Install Python virtual environment and dependencies"
    Write-Host "  start      - Start LANShare server in the background"
    Write-Host "  stop       - Stop the running LANShare server"
    Write-Host "  status     - Show current server state, LAN URLs, and peer count"
    Write-Host "  restart    - Restart the LANShare server"
    Write-Host "  update     - Check GitHub and update LANShare to the latest version"
    Write-Host "  purge      - Permanently clear all shared texts, files, and clipboard"
    Write-Host "  firewall   - Configure Windows Firewall inbound rule for Private LAN"
    Write-Host "  uninstall  - Safely remove virtual environment (preserves user data)"
    Write-Host "`nOptions:" -ForegroundColor Yellow
    Write-Host "  -OpenBrowser : Automatically open default browser after start"
    Write-Host "  -Port <num>  : Specify port (default: 8080)"
    Write-Host "  -Force       : Bypass confirmation prompts"
    Write-Host "  -PurgeData   : When uninstalling, also purge SQLite db and storage"
    Write-Host ""
}

switch ($Command.ToLower()) {
    "setup" {
        $script = Join-Path $ScriptsDir "install.ps1"
        & powershell -NoProfile -ExecutionPolicy Bypass -File $script
    }
    "start" {
        $script = Join-Path $ScriptsDir "start.ps1"
        $params = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $script)
        if ($OpenBrowser) { $params += "-OpenBrowser" }
        if ($Port -gt 0) { $params += @("-Port", "$Port") }
        & powershell @params
    }
    "stop" {
        $script = Join-Path $ScriptsDir "stop.ps1"
        & powershell -NoProfile -ExecutionPolicy Bypass -File $script
    }
    "status" {
        $script = Join-Path $ScriptsDir "status.ps1"
        & powershell -NoProfile -ExecutionPolicy Bypass -File $script
    }
    "restart" {
        Write-Host "Restarting LANShare..." -ForegroundColor Cyan
        $stopScript = Join-Path $ScriptsDir "stop.ps1"
        & powershell -NoProfile -ExecutionPolicy Bypass -File $stopScript
        Start-Sleep -Seconds 1
        $startScript = Join-Path $ScriptsDir "start.ps1"
        $params = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $startScript)
        if ($OpenBrowser) { $params += "-OpenBrowser" }
        if ($Port -gt 0) { $params += @("-Port", "$Port") }
        & powershell @params
    }
    "update" {
        $script = Join-Path $ScriptsDir "update.ps1"
        $params = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $script)
        if ($Force) { $params += "-Force" }
        & powershell @params
    }
    "purge" {
        if (-not $Force) {
            $confirm = Read-Host "Are you sure you want to permanently delete ALL shared texts, files, images, and clipboard data? [y/N]"
            if ($confirm -notmatch "^[yY](es)?$") {
                Write-Host "Purge operation cancelled." -ForegroundColor Yellow
                exit 0
            }
        }
        Write-Host "Purging all shared data..." -ForegroundColor Yellow
        $PortVal = 8080
        $ConfigFile = Join-Path $ProjectRoot "config\config.json"
        if (Test-Path $ConfigFile) {
            try { $PortVal = (Get-Content $ConfigFile -Raw | ConvertFrom-Json).port } catch {}
        }
        try {
            $res = Invoke-RestMethod -Uri "http://127.0.0.1:$PortVal/api/purge" -Method POST `
                                     -ContentType "application/json" `
                                     -Body '{"clear_texts":true,"clear_files":true,"clear_clipboard":true}' `
                                     -TimeoutSec 3 -ErrorAction Stop
            Write-Host "Successfully purged all previous shared data." -ForegroundColor Green
        } catch {
            # Direct Python fallback if server is offline
            $venvs = Get-ChildItem -Path $ProjectRoot -Directory -Filter ".venv*" -ErrorAction SilentlyContinue
            $py = $null
            foreach ($v in $venvs) {
                $candidate = Join-Path $v.FullName "Scripts\python.exe"
                if (Test-Path $candidate) { $py = $candidate; break }
            }
            if ($py) {
                & $py -c "from server.database import purge_everything; from server.file_manager import purge_all_storage_files; purge_everything(); purge_all_storage_files(); print('Purged directly via SQLite/storage.')"
                Write-Host "Successfully purged all previous shared data (offline mode)." -ForegroundColor Green
            } else {
                Write-Host "[ERROR] Could not connect to running server or locate Python environment." -ForegroundColor Red
            }
        }
    }
    "firewall" {
        $script = Join-Path $ScriptsDir "firewall.ps1"
        $portVal = if ($Port -gt 0) { $Port } else { 8080 }
        & powershell -NoProfile -ExecutionPolicy Bypass -File $script -Port $portVal
    }
    "uninstall" {
        $script = Join-Path $ScriptsDir "uninstall.ps1"
        $params = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $script)
        if ($PurgeData) { $params += "-PurgeData" }
        & powershell @params
    }
    default {
        Show-Help
    }
}
