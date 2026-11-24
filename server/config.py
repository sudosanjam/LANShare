"""
Configuration module for LANShare.
Loads settings from config/config.json and defines dynamic paths.
"""
from pathlib import Path
import json
import hashlib
from typing import List, Optional
from pydantic import BaseModel, Field


# Root directory of the project
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Core subdirectories
DATA_DIR = PROJECT_ROOT / "data"
STORAGE_DIR = PROJECT_ROOT / "storage"
FILES_DIR = STORAGE_DIR / "files"
IMAGES_DIR = STORAGE_DIR / "images"
TEMP_DIR = STORAGE_DIR / "temp"
LOGS_DIR = PROJECT_ROOT / "logs"
CONFIG_DIR = PROJECT_ROOT / "config"
WEB_DIR = PROJECT_ROOT / "web"

CONFIG_FILE = CONFIG_DIR / "config.json"
DB_FILE = DATA_DIR / "lanshare.db"
PID_FILE = DATA_DIR / "lanshare.pid"
LOG_FILE = LOGS_DIR / "server.log"


class AppConfig(BaseModel):
    host: str = Field(default="0.0.0.0", description="Host address to bind to")
    port: int = Field(default=8080, ge=1024, le=65535, description="Port to bind to")
    fallback_ports: List[int] = Field(
        default_factory=lambda: [8081, 8082, 8083, 8888, 9090],
        description="Fallback ports if default port is occupied"
    )
    auto_open_browser: bool = Field(default=False, description="Open default browser on start")
    max_file_size_mb: int = Field(default=2048, ge=1, le=102400, description="Max upload size in MB")
    retention_hours: int = Field(default=24, ge=0, description="Auto-cleanup retention in hours (0 = never)")
    theme: str = Field(default="dark", description="Default UI theme (dark/emerald/sapphire/amethyst/amber/light)")
    pin_enabled: bool = Field(default=False, description="Enable PIN authentication on LAN")
    pin_hash: str = Field(default="", description="SHA-256 hash of PIN")
    check_for_updates: bool = Field(default=True, description="Check for new updates from GitHub on startup")
    github_repo: str = Field(default="sudosanjam/LANShare", description="GitHub repository (owner/repo)")

    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    def verify_pin(self, pin: str) -> bool:
        if not self.pin_enabled:
            return True
        if not self.pin_hash:
            return True
        test_hash = hashlib.sha256(pin.encode("utf-8")).hexdigest()
        return test_hash == self.pin_hash

    def set_pin(self, pin: str) -> None:
        if not pin:
            self.pin_enabled = False
            self.pin_hash = ""
        else:
            self.pin_enabled = True
            self.pin_hash = hashlib.sha256(pin.encode("utf-8")).hexdigest()


def ensure_directories():
    """Ensure all required directories exist."""
    for path in [DATA_DIR, STORAGE_DIR, FILES_DIR, IMAGES_DIR, TEMP_DIR, LOGS_DIR, CONFIG_DIR, WEB_DIR]:
        path.mkdir(parents=True, exist_ok=True)


def load_config() -> AppConfig:
    """Load configuration from config/config.json with fallback defaults."""
    ensure_directories()
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return AppConfig(**data)
        except Exception:
            pass
    
    # If config file doesn't exist or is invalid, create default
    default_config = AppConfig()
    save_config(default_config)
    return default_config


def save_config(config: AppConfig) -> None:
    """Save configuration back to config/config.json."""
    ensure_directories()
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config.model_dump(), f, indent=2)


# Global config instance
config = load_config()
