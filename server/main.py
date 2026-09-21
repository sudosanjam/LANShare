"""
LANShare standalone server runner.
Directly invokes uvicorn with configured host, port, logging, and records its own runtime PID.
"""
import os
import sys
import uvicorn
from pathlib import Path

from server.config import config, PID_FILE, ensure_directories
from server.app import app, logger
from server.network import get_lan_info


def run_server():
    ensure_directories()
    
    # Record PID
    current_pid = os.getpid()
    with open(PID_FILE, "w", encoding="utf-8") as f:
        f.write(str(current_pid))
        
    lan_info = get_lan_info(config.port)
    logger.info(f"LANShare runner PID {current_pid} starting on port {config.port}")
    
    try:
        uvicorn.run(
            "server.app:app",
            host=config.host,
            port=config.port,
            log_level="info",
            access_log=True,
            lifespan="on"
        )
    finally:
        # Clean up PID file on exit
        if PID_FILE.exists():
            try:
                # Only remove if it contains our PID
                with open(PID_FILE, "r", encoding="utf-8") as f:
                    stored_pid = f.read().strip()
                if stored_pid == str(current_pid):
                    PID_FILE.unlink(missing_ok=True)
            except Exception:
                pass


if __name__ == "__main__":
    run_server()
