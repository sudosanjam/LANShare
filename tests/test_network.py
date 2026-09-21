"""
Tests for network detection and private IPv4 filtering.
"""
from server.network import (
    is_valid_private_ipv4,
    is_virtual_adapter,
    get_primary_lan_ip,
    get_lan_info
)


def test_private_ipv4_validation():
    """Verify private IPv4 ranges (10.x, 172.16-31.x, 192.168.x) and reject others."""
    assert is_valid_private_ipv4("192.168.1.50") is True
    assert is_valid_private_ipv4("10.0.0.1") is True
    assert is_valid_private_ipv4("172.20.10.2") is True
    assert is_valid_private_ipv4("127.0.0.1") is False  # Loopback
    assert is_valid_private_ipv4("169.254.1.1") is False  # APIPA / Link-local
    assert is_valid_private_ipv4("8.8.8.8") is False  # Public IP
    assert is_valid_private_ipv4("invalid-ip") is False


def test_virtual_adapter_filtering():
    """Verify virtual adapters are detected by keywords."""
    assert is_virtual_adapter("vEthernet (Default Switch)") is True
    assert is_virtual_adapter("VirtualBox Host-Only Network") is True
    assert is_virtual_adapter("VMware Network Adapter VMnet1") is True
    assert is_virtual_adapter("WSL") is True
    assert is_virtual_adapter("Tailscale") is True
    assert is_virtual_adapter("Wi-Fi") is False
    assert is_virtual_adapter("Ethernet") is False


def test_lan_info_generation():
    """Verify get_lan_info returns expected structure."""
    info = get_lan_info(8080)
    assert "primary_ip" in info
    assert "local_url" in info
    assert "lan_url" in info
    assert info["port"] == 8080
    assert info["local_url"] == "http://127.0.0.1:8080"
