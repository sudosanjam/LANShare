<p align="center">
  <img src="assets/logo.png" width="128" height="128" alt="LANShare Logo">
</p>

<h1 align="center">LANShare</h1>

<p align="center">
  <strong>Fast, privacy-focused, zero-cloud local-network sharing utility for Windows and LAN devices.</strong>
</p>

---
## Screenshots

<p align="center">
  <img src="assets/lanshare-preview.jpg" alt="LANShare Web Interface" width="100%" />
</p>

---


## 1. Overview

* **100% Offline & Self-Hosted**: Operates exclusively over your local area network (LAN). Requires no internet connection, no cloud accounts, no third-party APIs, and no external CDNs.
* **Direct Web Browser Launch & System Tray**: Executing `start.bat` immediately minimizes any CLI window to the Windows System Tray and opens the web interface directly in your default browser.
* **Full-Featured Tray Controls**: Right-click the system tray icon to copy LAN/Local share links, open the shared storage folder, toggle the CLI console window, view logs, restart, or exit cleanly.
* **Customizable Jewel-Toned Themes**: Choose from Crimson (Obsidian Red), Emerald (Deep Jade), Sapphire (Midnight Cobalt), Amethyst (Royal Violet), Topaz (Obsidian Gold), or Light (Rose Quartz) directly in the Settings menu with persistent preferences.
* **Direct File & Image Renaming**: Rename any uploaded file or image directly in the web UI. Files download with the renamed filename automatically across all connected devices.
* **Dual-Boot Windows Ready**: Built for dual-installation systems (e.g. Gaming Windows and Work Windows) residing on a shared NTFS data drive. Each Windows installation maintains its own isolated virtual environment while seamlessly sharing the same SQLite database, configuration, and file storage.
* **Real-Time WebSocket Sync**: Instant, bidirectional synchronization across all connected PCs, smartphones, and tablets. Edits, uploads, renames, and clipboard updates reflect immediately without refreshing.
* **True One-Click Windows Installers**: Double-click `setup.bat` or `start.bat`. On a completely fresh Windows installation, missing dependencies (such as Python) are handled and configured automatically.

---

## 2. System Architecture

```text
LANShare/
├── assets/                      # Application Logos & Icons
│   ├── logo.png                 # Retro LANShare application logo
│   ├── logo_full.png            # Full resolution original logo artwork
│   ├── icon.ico                 # Windows LANShare application icon
│   ├── setup.ico                # Windows Setup installer icon
│   └── update.ico               # Windows Updater icon
│
├── server/                      # Backend FastAPI Application
│   ├── app.py                   # REST API routes & WebSocket hub
│   ├── config.py                # Dynamic configuration & path resolution
│   ├── database.py              # SQLite (WAL mode) data layer
│   ├── websocket_manager.py     # Real-time WebSocket connection manager
│   ├── network.py               # Active private LAN IPv4 detector
│   ├── file_manager.py          # Secure streaming uploads & downloads
│   ├── tray.py                  # Windows system tray manager & context menu
│   └── cleanup.py               # Background retention cleaner
│
├── web/                         # 100% Offline Frontend SPA
│   ├── index.html               # Semantic, mobile-responsive layout
│   ├── assets/                  # Web icons & logos
│   ├── css/
│   │   └── style.css            # Jewel-toned Obsidian & Light UI themes
│   └── js/
│       ├── app.js               # Reactive state controller & sync logic
│       └── qrcode.min.js        # Bundled offline client-side QR generator
│
├── data/                        # Shared Application Data (NTFS Shared)
│   └── lanshare.db              # SQLite database (Texts, Clipboard, Metadata)
│
├── storage/                     # Binary File Storage (NTFS Shared)
│   ├── files/                   # Uploaded general files
│   ├── images/                  # Uploaded / pasted images
│   └── temp/                    # Upload chunk staging
│
├── config/                      # Configuration (NTFS Shared)
│   └── config.json              # Port, retention, size limits, theme, PIN
│
├── logs/                        # Server Operational Logs
│   └── server.log               # Rotating server logs
│
├── scripts/                     # Management, CLI & Batch Scripts
│   ├── install.ps1              # Environment & dependency setup
│   ├── start.ps1                # Background process launcher & PID tracker
│   ├── stop.ps1                 # Safe process terminator
│   ├── status.ps1               # Health inspector
│   ├── update.ps1               # GitHub updater script
│   ├── detect-ip.ps1            # LAN IPv4 detection
│   ├── firewall.ps1             # Windows Firewall Private LAN rule helper
│   ├── uninstall.ps1            # Safe uninstaller
│   ├── lanshare.cmd             # Universal Windows Command / Terminal CLI
│   ├── lanshare.ps1             # Unified PowerShell CLI
│   ├── setup.bat                # Batch setup launcher
│   ├── start.bat                # Batch start launcher
│   ├── update.bat               # Batch updater launcher
│   ├── stop.bat                 # Batch stop launcher
│   ├── status.bat               # Batch status launcher
│   ├── uninstall.bat            # Batch uninstall launcher
│   └── requirements.txt         # Python dependencies
│
├── Setup.exe                    # Native Windows setup executable with installer icon
├── LANShare.exe                 # Native Windows launcher executable with application icon
├── Update.exe                   # Native Windows updater executable with updater icon
└── README.md                    # This document
```

---

## 3. Requirements

* **Operating System**: Windows 10 / 11 (or Server)
* **Python**: Python 3.8+ (Automatically installed if not found)
* **Network**: Connected to a local Wi-Fi or Ethernet network (Private network profile recommended)

---

## 4. Quick Start (Zero-Friction One-Click Setup & Run)

### First-Time Setup
Simply download the ZIP from GitHub, extract it anywhere, and:
* **Double-click `Setup.exe`** (has the retro installer icon, just like a game installer!), or
* **Double-click `scripts\setup.bat`**, or
* In Command Prompt / PowerShell:
```cmd
scripts\lanshare setup
```
*(No manual `Set-ExecutionPolicy` or allowing scripts needed; setup automatically handles unblocking and execution permissions!)*

Setup will:
1. Detect or silently install Python 3.11 if not present.
2. Build an isolated virtual environment and install dependencies.
3. Configure Windows Firewall for Private LAN sharing.
4. Create **Desktop**, **Start Menu**, and **Browser shortcuts** with the custom LANShare icon.
5. Immediately launch LANShare and open your default browser to `http://127.0.0.1:8080`!

### Starting LANShare Anytime
* Double-click **`LANShare.exe`** (or the Desktop shortcut `LANShare`), or
* Double-click **`scripts\start.bat`**, or
* In Terminal / CMD: `scripts\lanshare start`

Output:
```text
LANShare started.

Local:
http://127.0.0.1:8080

LAN:
http://192.168.1.56:8080

PID:
18472
```

The shell returns immediately and LANShare continues running silently in the background.

### Checking Server Status
```powershell
.\scripts\lanshare.ps1 status
```
*or double-click `scripts\status.bat`.*

### Stopping LANShare
```powershell
.\scripts\lanshare.ps1 stop
```
*or double-click `scripts\stop.bat`.*

### Restarting LANShare
```powershell
.\scripts\lanshare.ps1 restart
```

### Checking for & Applying Updates
LANShare includes an automated updater that scans GitHub for new versions:
* **Non-Intrusive Notification**: Whenever LANShare launches, it scans GitHub in the background. If a new version or commit is detected, a subtle indicator pill appears in the web interface header. Clicking it opens full release notes and a one-click "INSTALL UPDATE NOW" action.
* **Turn On/Off in Settings**: In the web UI Settings modal, toggle **"Check for Updates on Startup"** on or off to suit your preferences.
* **Manual One-Click Update**: Double-click **`Update.exe`** (or **`scripts\update.bat`**) anytime to scan GitHub, download updates, refresh dependencies, migrate database schema, and restart LANShare while preserving all your shared files and settings.
* Or from terminal:
```cmd
scripts\lanshare update
```

### Clearing / Purging All Previous Data
To permanently wipe previous shared texts, files, images, and clipboard data:
```powershell
.\scripts\lanshare.ps1 purge
```
*(Or use the **"CLEAR ALL PREVIOUS DATA"** button in the Web UI Settings modal).*

---

## 5. Connecting Other Devices

1. Open `http://<LAN-IP>:8080` from your phone, laptop, or tablet on the same Wi-Fi.
2. Alternatively, scan the **on-screen QR Code** directly with your phone's camera.
3. Every connected device appears in real-time in the **Connected Peers** list.

---

## 6. Dual-Boot Windows Configuration (Gaming & Work Windows)

When LANShare resides on a shared NTFS partition (e.g. `D:\LANShare`):

```text
Gaming Windows                        Work Windows
      │                                     │
      ├──── .venv-gaming-pc\                ├──── .venv-work-laptop\
      │                                     │
      └───────────────────┬─────────────────┘
                          │
                   D:\LANShare\
                   ├── data\lanshare.db
                   ├── storage\
                   └── config\config.json
```

1. **Boot into Gaming Windows**:
   Run `setup.bat` (or `.\lanshare.ps1 setup`). This creates `.venv-gaming-pc` and initializes the shared database and storage.
2. **Boot into Work Windows**:
   Run `setup.bat` (or `.\lanshare.ps1 setup`). This creates `.venv-work-laptop` and safely reuses the existing `data/`, `storage/`, and `config/` folders without overwriting any user content.
3. **Daily Usage**:
   Run `start.bat` or `.\lanshare.ps1 start` from whichever OS you are currently in. All texts, files, and images will persist seamlessly across reboots.

---

## 7. Windows Firewall Configuration

To allow inbound connections from other devices on your home network:

```powershell
.\lanshare.ps1 firewall
```

> [!NOTE]
> This creates a Windows Defender Firewall rule named `LANShare-Inbound-TCP-8080` strictly restricted to **Private Networks**. It will never open ports on Public (untrusted) networks.

---

## 8. Configuration Reference (`config/config.json`)

```json
{
  "host": "0.0.0.0",
  "port": 8080,
  "fallback_ports": [8081, 8082, 8083, 8888, 9090],
  "auto_open_browser": false,
  "max_file_size_mb": 2048,
  "retention_hours": 24,
  "theme": "dark",
  "pin_enabled": false,
  "pin_hash": ""
}
```

* `port`: Listening port (default `8080`).
* `max_file_size_mb`: Upload size ceiling (default 2 GB).
* `retention_hours`: Automatic background cleanup of files/images older than this threshold (set to `0` to keep forever). Text notes are never automatically deleted.
* `auto_open_browser`: Automatically launch default browser when starting.
* `pin_enabled` & `pin_hash`: Optional PIN protection on the LAN interface.

---

## 9. Security Model

* **Local Network Isolation**: No outbound telemetry or external server connections.
* **Path Traversal Protection**: Uploaded files and download paths are resolved against strict base directories with `Path.resolve().is_relative_to()`.
* **Safe Filename Sanitization**: Windows reserved names (`CON`, `PRN`, `AUX`, `NUL`, `COM1-9`, `LPT1-9`) and path traversal sequences (`../`, `..\`) are sanitized.
* **Protected System Files**: Source code, database files, and virtual environments cannot be accessed or listed through the HTTP server.

---

## 10. Backup & Restore

To back up all your shared content, simply copy:
* `data/lanshare.db` (All text notes, clipboard history, and file records)
* `storage/` (All uploaded files and images)
* `config/config.json` (Your custom settings)

---

## 11. Uninstallation

```powershell
.\lanshare.ps1 uninstall
```
*or double-click `uninstall.bat`.*

To also purge SQLite data and file storage:
```powershell
.\lanshare.ps1 uninstall -PurgeData
```
