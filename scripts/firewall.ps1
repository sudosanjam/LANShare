<#
.SYNOPSIS
    Windows Defender Firewall Configuration Helper for LANShare.
.DESCRIPTION
    Adds or removes an inbound TCP rule for the LANShare port, restricted to Private networks only.
#>

[CmdletBinding()]
param(
    [int]$Port = 8080,
    [switch]$Remove
)

$RuleName = "LANShare-Inbound-TCP-$Port"

function Test-IsAdmin {
    $currentPrincipal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    return $currentPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if (-not (Test-IsAdmin)) {
    Write-Host "[!] Administrator privileges required to configure Windows Firewall." -ForegroundColor Yellow
    Write-Host "Re-launching with elevated permissions..."
    $scriptPath = $PSCommandPath
    $argList = "-NoProfile -ExecutionPolicy Bypass -File `"$scriptPath`" -Port $Port"
    if ($Remove) { $argList += " -Remove" }
    
    Start-Process powershell -Verb RunAs -ArgumentList $argList
    exit 0
}

if ($Remove) {
    Write-Host "Removing Windows Firewall rule '$RuleName'..." -ForegroundColor Yellow
    Remove-NetFirewallRule -DisplayName $RuleName -ErrorAction SilentlyContinue
    Write-Host "Firewall rule removed successfully." -ForegroundColor Green
    exit 0
}

Write-Host "Configuring Windows Firewall for LANShare on port $Port (Private networks only)..." -ForegroundColor Cyan

# Remove existing if any
Remove-NetFirewallRule -DisplayName $RuleName -ErrorAction SilentlyContinue

try {
    New-NetFirewallRule -DisplayName $RuleName `
                        -Direction Inbound `
                        -Protocol TCP `
                        -LocalPort $Port `
                        -Action Allow `
                        -Profile Private `
                        -Description "Allow LANShare local network file and text sharing on Private LAN" `
                        -ErrorAction Stop | Out-Null
                        
    Write-Host "Firewall rule '$RuleName' created successfully (Restricted to Private networks)." -ForegroundColor Green
} catch {
    Write-Host "[ERROR] Failed to add firewall rule: $_" -ForegroundColor Red
    exit 1
}
