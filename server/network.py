"""
Network utilities for LANShare.
Detects active private LAN IPv4 addresses, filtering out virtual adapters (Docker, WSL, Hyper-V, VMware, VPNs).
"""
import socket
import ipaddress
import re
from typing import List, Dict, Any, Optional

try:
    import psutil
except ImportError:
    psutil = None


# Patterns for virtual or tunnel interfaces to deprioritize/exclude
VIRTUAL_IFACE_PATTERNS = [
    re.compile(r"vethernet", re.IGNORECASE),
    re.compile(r"virtualbox", re.IGNORECASE),
    re.compile(r"vmware", re.IGNORECASE),
    re.compile(r"wsl", re.IGNORECASE),
    re.compile(r"docker", re.IGNORECASE),
    re.compile(r"tailscale", re.IGNORECASE),
    re.compile(r"zerotier", re.IGNORECASE),
    re.compile(r"tap", re.IGNORECASE),
    re.compile(r"tun", re.IGNORECASE),
    re.compile(r"vpn", re.IGNORECASE),
    re.compile(r"loopback", re.IGNORECASE),
    re.compile(r"npcap", re.IGNORECASE),
    re.compile(r"hyper-v", re.IGNORECASE),
    re.compile(r"bluetooth", re.IGNORECASE),
]


def is_valid_private_ipv4(ip_str: str) -> bool:
    """Check if an IP string is a valid private IPv4 address (RFC 1918)."""
    try:
        ip = ipaddress.IPv4Address(ip_str)
        return ip.is_private and not ip.is_loopback and not ip.is_link_local
    except Exception:
        return False


def is_virtual_adapter(name: str) -> bool:
    """Determine if an interface name belongs to a virtual adapter."""
    return any(pattern.search(name) for pattern in VIRTUAL_IFACE_PATTERNS)


def get_routing_primary_ip() -> Optional[str]:
    """
    Attempt to find the primary outbound private IPv4 address by probing
    routing table using a dummy UDP socket (no actual packets are sent).
    """
    # Probe common gateway/LAN target broadcast/addresses
    targets = [
        ("192.168.1.1", 80),
        ("10.255.255.255", 80),
        ("172.16.0.1", 80),
        ("8.8.8.8", 80)
    ]
    for target, port in targets:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.2)
            s.connect((target, port))
            ip = s.getsockname()[0]
            s.close()
            if is_valid_private_ipv4(ip):
                return ip
        except Exception:
            continue
    return None


def get_all_lan_ips() -> List[Dict[str, Any]]:
    """
    Enumerate all private IPv4 network interfaces on the machine.
    Returns list of dicts with interface name, IP, and whether it's physical.
    """
    interfaces = []
    
    if psutil:
        try:
            addrs = psutil.net_if_addrs()
            stats = psutil.net_if_stats()
            
            for iface_name, addr_list in addrs.items():
                # Check if interface is up
                is_up = stats[iface_name].isup if iface_name in stats else True
                if not is_up:
                    continue
                    
                is_virt = is_virtual_adapter(iface_name)
                
                for addr in addr_list:
                    if addr.family == socket.AF_INET:
                        ip_str = addr.address
                        if is_valid_private_ipv4(ip_str):
                            interfaces.append({
                                "name": iface_name,
                                "ip": ip_str,
                                "is_virtual": is_virt,
                                "netmask": addr.netmask
                            })
        except Exception:
            pass

    # Fallback if psutil fails or found nothing
    if not interfaces:
        try:
            hostname = socket.gethostname()
            for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
                ip = info[4][0]
                if is_valid_private_ipv4(ip):
                    interfaces.append({
                        "name": "Default",
                        "ip": ip,
                        "is_virtual": False,
                        "netmask": "255.255.255.0"
                    })
        except Exception:
            pass

    return interfaces


def get_primary_lan_ip() -> str:
    """
    Determine the best private LAN IPv4 address.
    1. Check routing primary IP.
    2. Check physical (non-virtual) UP interfaces.
    3. Check any private LAN IP.
    4. Fallback to 127.0.0.1.
    """
    # 1. Routing probe
    routing_ip = get_routing_primary_ip()
    
    # 2. Check all interfaces
    all_ifaces = get_all_lan_ips()
    
    # Check if routing IP matches a non-virtual adapter
    if routing_ip:
        for iface in all_ifaces:
            if iface["ip"] == routing_ip and not iface["is_virtual"]:
                return routing_ip
                
    # Check non-virtual interfaces
    physical_ips = [iface["ip"] for iface in all_ifaces if not iface["is_virtual"]]
    if physical_ips:
        if routing_ip in physical_ips:
            return routing_ip
        return physical_ips[0]

    # If routing IP was found even if adapter name was ambiguous
    if routing_ip:
        return routing_ip

    # Any private IP found
    if all_ifaces:
        return all_ifaces[0]["ip"]

    return "127.0.0.1"


def get_lan_info(port: int = 8080) -> Dict[str, Any]:
    """Return comprehensive LAN connection info."""
    primary_ip = get_primary_lan_ip()
    all_ifaces = get_all_lan_ips()
    unique_ips = list(dict.fromkeys([primary_ip] + [i["ip"] for i in all_ifaces]))
    
    return {
        "primary_ip": primary_ip,
        "local_url": f"http://127.0.0.1:{port}",
        "lan_url": f"http://{primary_ip}:{port}",
        "all_urls": [f"http://{ip}:{port}" for ip in unique_ips],
        "port": port
    }
