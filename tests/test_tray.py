"""
Tests for LANShare system tray manager and Windows integration helpers.
"""
import pytest
from pathlib import Path
from server.tray import (
    TrayManager, copy_to_clipboard, get_console_hwnd,
    is_console_visible, hide_console, show_console
)
from server.config import STORAGE_DIR, LOG_FILE


def test_clipboard_copy():
    """Verify that copy_to_clipboard executes without errors."""
    res = copy_to_clipboard("test-lanshare-clipboard-data")
    assert res is True


def test_console_helpers():
    """Verify console window detection functions execute cleanly."""
    hwnd = get_console_hwnd()
    # In headless / runner environment, hwnd might be 0, but call should not fail
    assert isinstance(hwnd, (int, type(None)))
    vis = is_console_visible()
    assert isinstance(vis, bool)


def test_tray_manager_initialization():
    """Verify TrayManager instantiates and builds its context menu without errors."""
    tm = TrayManager(
        port=8080,
        lan_ip="192.168.1.50",
        storage_dir=STORAGE_DIR,
        log_file=LOG_FILE
    )
    assert tm.local_url == "http://127.0.0.1:8080"
    assert tm.lan_url == "http://192.168.1.50:8080"

    img = tm._load_icon_image()
    assert img is not None
    assert img.size[0] > 0 and img.size[1] > 0

    menu = tm.create_menu()
    assert menu is not None
    # Verify items exist
    item_titles = [getattr(i, 'text', '') for i in menu.items if hasattr(i, 'text')]
    assert any("Open LANShare" in t for t in item_titles)
    assert any("Copy LAN URL" in t for t in item_titles)
    assert any("Copy Local URL" in t for t in item_titles)
    assert any("Show Console Window" in t for t in item_titles)
    assert any("Open Storage Folder" in t for t in item_titles)
    assert any("Exit LANShare" in t for t in item_titles)


def test_icon_and_launcher_assets():
    """Verify application icons and compiled launchers exist."""
    project_root = Path(__file__).parent.parent
    ico_file = project_root / "assets" / "icon.ico"
    assert ico_file.exists()
    assert ico_file.stat().st_size > 0

    manifest_file = project_root / "web" / "manifest.json"
    assert manifest_file.exists()

    icon_192 = project_root / "web" / "assets" / "icon-192.png"
    assert icon_192.exists()
