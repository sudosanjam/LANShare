"""
Background retention cleaner for LANShare.
Periodically purges expired files and images according to config.retention_hours.
"""
import asyncio
import logging
import time
from pathlib import Path
from datetime import datetime, timezone, timedelta

from .config import config, TEMP_DIR
from .database import get_expired_files, delete_file_record
from .file_manager import delete_file

logger = logging.getLogger("lanshare.cleanup")


def clean_temp_directory():
    """Remove temporary files older than 1 hour."""
    if not TEMP_DIR.exists():
        return
    now = time.time()
    for temp_file in TEMP_DIR.iterdir():
        if temp_file.is_file() and not temp_file.name.startswith("."):
            try:
                if now - temp_file.stat().st_mtime > 3600:
                    temp_file.unlink(missing_ok=True)
            except Exception:
                pass


def run_retention_cleanup() -> int:
    """Check and delete files older than retention_hours. Returns count of deleted files."""
    clean_temp_directory()
    
    retention_hours = config.retention_hours
    if retention_hours <= 0:
        return 0  # Retention disabled (keep forever)
        
    expired = get_expired_files(retention_hours)
    deleted_count = 0
    
    for file_info in expired:
        file_id = file_info["id"]
        if delete_file(file_id):
            deleted_count += 1
            
    if deleted_count > 0:
        logger.info(f"Retention cleanup purged {deleted_count} expired files (> {retention_hours}h old).")
        
    return deleted_count


async def cleanup_loop():
    """Background async task running cleanup every hour."""
    while True:
        try:
            await asyncio.sleep(3600)  # Check every hour
            run_retention_cleanup()
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"Error during retention cleanup: {e}")
