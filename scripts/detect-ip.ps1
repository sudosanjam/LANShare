<#
.SYNOPSIS
    LANShare LAN IPv4 address detection utility.
.DESCRIPTION
    Detects the primary active private LAN IPv4 address on Windows,
    filtering out virtual network adapters (Docker, WSL, Hyper-V, VMware, VirtualBox, VPNs).
#>

[CmdletBinding()]
param()

$VirtualKeywords = @("vethernet", "virtualbox", "vmware", "wsl", "docker", "tailscale", "zerotier", "tap", "tun", "vpn", "loopback", "npcap", "bluetooth")

function Test-IsPrivateIPv4 ($IpAddress) {
    if (-not $IpAddress) { return $false }
    try {
        $ip = [System.Net.IPAddress]::Parse($IpAddress)
        $bytes = $ip.GetAddressBytes()
        
        # 10.0.0.0/8
        if ($bytes[0] -eq 10) { return $true }
        # 172.16.0.0/12
        if ($bytes[0] -eq 172 -and ($bytes[1] -ge 16 -and $bytes[1] -le 31)) { return $true }
        # 192.168.0.0/16
        if ($bytes[0] -eq 192 -and $bytes[1] -eq 168) { return $true }
        
        return $false
    } catch {
        return $false
    }
}

function Get-PrimaryLanIP {
    # 1. Routing Table Probe (Default Gateway interface)
    try {
        $defaultRoute = Get-NetRoute -DestinationPrefix "0.0.0.0/0" -ErrorAction SilentlyContinue | 
            Sort-Object RouteMetric | Select-Object -First 1

        if ($defaultRoute) {
            $ifaceIndex = $defaultRoute.InterfaceIndex
            $ipObj = Get-NetIPAddress -InterfaceIndex $ifaceIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue | 
                Where-Object { (Test-IsPrivateIPv4 $_.IPAddress) } | Select-Object -First 1

            if ($ipObj) {
                $alias = (Get-NetAdapter -InterfaceIndex $ifaceIndex -ErrorAction SilentlyContinue).Name
                $isVirtual = $false
                foreach ($kw in $VirtualKeywords) {
                    if ($alias -match $kw) { $isVirtual = $true; break }
                }
                if (-not $isVirtual) {
                    return $ipObj.IPAddress
                }
            }
        }
    } catch {}

    # 2. Enumerate Physical Network Adapters (Up and Connected)
    try {
        $adapters = Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq "Up" }
        foreach ($adapter in $adapters) {
            $isVirtual = $false
            foreach ($kw in $VirtualKeywords) {
                if ($adapter.Name -match $kw -or $adapter.InterfaceDescription -match $kw) {
                    $isVirtual = $true
                    break
                }
            }
            if (-not $isVirtual) {
                $ipObj = Get-NetIPAddress -InterfaceIndex $adapter.InterfaceIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue |
                    Where-Object { (Test-IsPrivateIPv4 $_.IPAddress) } | Select-Object -First 1
                if ($ipObj) {
                    return $ipObj.IPAddress
                }
            }
        }
    } catch {}

    # 3. Any private IPv4
    try {
        $anyPrivate = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
            Where-Object { (Test-IsPrivateIPv4 $_.IPAddress) } | Select-Object -First 1
        if ($anyPrivate) {
            return $anyPrivate.IPAddress
        }
    } catch {}

    return "127.0.0.1"
}

$detected = Get-PrimaryLanIP
Write-Output $detected
