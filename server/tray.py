"""
System Tray Manager for LANShare.
Provides Windows system tray icon, right-click context menu, console visibility control,
URL copying, storage folder explorer, and graceful process lifecycle controls.
"""
import os
import sys
import time
import webbrowser
import threading
import logging
from pathlib import Path
from typing import Optional, Callable

import pystray
from pystray import MenuItem as item, Menu
from PIL import Image

import ctypes
from ctypes import c_void_p, c_size_t, c_uint, c_int

logger = logging.getLogger("lanshare.tray")

# Win32 definitions
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

kernel32.GetConsoleWindow.restype = c_void_p
user32.ShowWindow.argtypes = [c_void_p, c_int]
user32.IsWindowVisible.argtypes = [c_void_p]
user32.SetForegroundWindow.argtypes = [c_void_p]

kernel32.GlobalAlloc.restype = c_void_p
kernel32.GlobalAlloc.argtypes = [c_uint, c_size_t]
kernel32.GlobalLock.restype = c_void_p
kernel32.GlobalLock.argtypes = [c_void_p]
kernel32.GlobalUnlock.argtypes = [c_void_p]
user32.SetClipboardData.argtypes = [c_uint, c_void_p]
user32.SetClipboardData.restype = c_void_p

SW_HIDE = 0
SW_SHOW = 5
SW_RESTORE = 9
CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002


def copy_to_clipboard(text: str) -> bool:
    """Copy unicode text to the Windows system clipboard without external dependencies."""
    if not user32.OpenClipboard(None):
        return False
    try:
        user32.EmptyClipboard()
        data = text.encode("utf-16le") + b"\x00\x00"
        h_mem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not h_mem:
            return False
        ptr = kernel32.GlobalLock(h_mem)
        if not ptr:
            return False
        ctypes.memmove(ptr, data, len(data))
        kernel32.GlobalUnlock(h_mem)
        user32.SetClipboardData(CF_UNICODETEXT, h_mem)
        return True
    except Exception as e:
        logger.warning(f"Failed to copy to clipboard: {e}")
        return False
    finally:
        user32.CloseClipboard()


def get_console_hwnd():
    """Return the HWND of the console window attached to this process."""
    return kernel32.GetConsoleWindow()


def is_console_visible() -> bool:
    """Check if the attached console window is currently visible."""
    hwnd = get_console_hwnd()
    if not hwnd:
        return False
    return bool(user32.IsWindowVisible(hwnd))


def hide_console():
    """Minimize / hide the attached console window from the desktop."""
    hwnd = get_console_hwnd()
    if hwnd:
        user32.ShowWindow(hwnd, SW_HIDE)


def show_console():
    """Show and bring the console window to the foreground."""
    hwnd = get_console_hwnd()
    if hwnd:
        user32.ShowWindow(hwnd, SW_RESTORE)
        user32.SetForegroundWindow(hwnd)
    else:
        # If launched detached or without a console, allocate one dynamically
        kernel32.AllocConsole()
        new_hwnd = get_console_hwnd()
        if new_hwnd:
            user32.ShowWindow(new_hwnd, SW_SHOW)
            user32.SetForegroundWindow(new_hwnd)


class TrayManager:
    """Manages the LANShare system tray icon, notification, and user actions."""

    def __init__(
        self,
        port: int,
        lan_ip: str,
        storage_dir: Path,
        log_file: Path,
        on_exit_callback: Optional[Callable[[], None]] = None,
        on_restart_callback: Optional[Callable[[], None]] = None
    ):
        self.port = port
        self.lan_ip = lan_ip
        self.storage_dir = Path(storage_dir)
        self.log_file = Path(log_file)
        self.on_exit_callback = on_exit_callback
        self.on_restart_callback = on_restart_callback

        self.local_url = f"http://127.0.0.1:{self.port}"
        self.lan_url = f"http://{self.lan_ip}:{self.port}"
        self.icon: Optional[pystray.Icon] = None
        self._is_running = False

    def _load_icon_image(self) -> Image.Image:
        """Load the retro icon image for the tray, or fallback to generated icon."""
        candidates = [
            Path(__file__).parent.parent / "assets" / "icon.ico",
            Path(__file__).parent.parent / "assets" / "logo.png",
            Path(__file__).parent.parent / "web" / "assets" / "logo.png",
            Path(__file__).parent / "tray_icon.png",
            Path(__file__).parent / "tray_icon.ico",
        ]
        for c in candidates:
            if c.exists():
                try:
                    img = Image.open(c)
                    img.load()
                    return img
                except Exception as e:
                    logger.warning(f"Could not load icon {c}: {e}")

        # Fallback icon: dark crimson circle with metallic rim
        fallback = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        from PIL import ImageDraw
        draw = ImageDraw.Draw(fallback)
        draw.ellipse((2, 2, 62, 62), fill=(180, 20, 45, 255), outline=(220, 225, 230, 255), width=3)
        draw.ellipse((18, 18, 46, 46), fill=(240, 40, 70, 255))
        return fallback

    def _action_open_web(self, icon=None, item=None):
        """Open web browser to local URL."""
        webbrowser.open(self.local_url)

    def _action_copy_lan_url(self, icon=None, item=None):
        """Copy LAN URL to clipboard and notify."""
        if copy_to_clipboard(self.lan_url):
            if self.icon and self.icon.HAS_NOTIFICATION:
                try:
                    self.icon.notify(f"Copied LAN URL:\n{self.lan_url}", "LANShare")
                except Exception:
                    pass

    def _action_copy_local_url(self, icon=None, item=None):
        """Copy Local URL to clipboard and notify."""
        if copy_to_clipboard(self.local_url):
            if self.icon and self.icon.HAS_NOTIFICATION:
                try:
                    self.icon.notify(f"Copied Local URL:\n{self.local_url}", "LANShare")
                except Exception:
                    pass

    def _action_toggle_console(self, icon=None, item=None):
        """Toggle console window visibility."""
        if is_console_visible():
            hide_console()
        else:
            show_console()

    def _action_open_storage(self, icon=None, item=None):
        """Open the shared storage directory in Windows Explorer."""
        if self.storage_dir.exists():
            try:
                os.startfile(str(self.storage_dir))
            except Exception as e:
                logger.warning(f"Failed to open storage directory: {e}")

    def _action_view_logs(self, icon=None, item=None):
        """Open the server log file in the default text viewer."""
        if self.log_file.exists():
            try:
                os.startfile(str(self.log_file))
            except Exception as e:
                logger.warning(f"Failed to open log file: {e}")

    def _action_restart(self, icon=None, item=None):
        """Restart the server."""
        if self.icon:
            try:
                self.icon.notify("Restarting LANShare server...", "LANShare")
            except Exception:
                pass
        if self.on_restart_callback:
            self.on_restart_callback()

    def _action_exit(self, icon=None, item=None):
        """Cleanly exit LANShare and stop the server."""
        self._is_running = False
        if self.icon:
            self.icon.stop()
        if self.on_exit_callback:
            self.on_exit_callback()

    def create_menu(self) -> Menu:
        """Build the tray context menu."""
        return Menu(
            item(
                "Open LANShare Web Interface",
                self._action_open_web,
                default=True
            ),
            Menu.SEPARATOR,
            item(
                f"Copy LAN URL ({self.lan_ip})",
                self._action_copy_lan_url
            ),
            item(
                "Copy Local URL (127.0.0.1)",
                self._action_copy_local_url
            ),
            Menu.SEPARATOR,
            item(
                "Show Console Window",
                self._action_toggle_console,
                checked=lambda item: is_console_visible()
            ),
            item(
                "Open Storage Folder",
                self._action_open_storage
            ),
            item(
                "View Server Logs",
                self._action_view_logs
            ),
            Menu.SEPARATOR,
            item(
                "Restart Server",
                self._action_restart
            ),
            item(
                "Exit LANShare",
                self._action_exit
            )
        )

    def start(self):
        """Start the system tray icon in a dedicated background worker thread."""
        try:
            icon_img = self._load_icon_image()
            self.icon = pystray.Icon(
                name="LANShare",
                icon=icon_img,
                title=f"LANShare - {self.lan_url} (Active)",
                menu=self.create_menu()
            )
            self._is_running = True
            self.icon.run_detached()
            logger.info("LANShare system tray icon initialized successfully.")
        except Exception as e:
            logger.error(f"Failed to start system tray icon: {e}")

    def stop(self):
        """Stop and remove the tray icon."""
        self._is_running = False
        if self.icon:
            try:
                self.icon.stop()
            except Exception:
                pass
