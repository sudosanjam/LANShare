"""
LANShare standalone server runner.
Runs uvicorn with system tray integration, automatic console minimization,
configurable browser launch, and process lifecycle management.
"""
import os
import sys
import time
import argparse
import webbrowser
import subprocess
import threading
import uvicorn
from pathlib import Path

from server.config import config, PID_FILE, LOG_FILE, STORAGE_DIR, PROJECT_ROOT, ensure_directories
from server.app import app, logger
from server.network import get_lan_info
from server.tray import TrayManager, hide_console, show_console


def run_server():
    parser = argparse.ArgumentParser(description="LANShare Server Runner")
    parser.add_argument("--show-console", action="store_true", help="Do not hide the console window")
    parser.add_argument("--open-browser", action="store_true", help="Launch browser upon startup")
    parser.add_argument("--port", type=int, default=0, help="Port to run on")
    args, _ = parser.parse_known_args()

    # Minimize console to tray unless explicitly requested to stay in foreground
    if not args.show_console:
        hide_console()

    ensure_directories()

    port = args.port if args.port > 0 else config.port

    # Record PID
    current_pid = os.getpid()
    with open(PID_FILE, "w", encoding="utf-8") as f:
        f.write(str(current_pid))

    lan_info = get_lan_info(port)
    lan_ip = lan_info.get("lan_ip", "127.0.0.1")
    logger.info(f"LANShare runner PID {current_pid} starting on port {port}")

    # Uvicorn server setup
    uvicorn_config = uvicorn.Config(
        app="server.app:app",
        host=config.host,
        port=port,
        log_level="info",
        access_log=True,
        lifespan="on"
    )
    server = uvicorn.Server(config=uvicorn_config)

    def on_exit():
        logger.info("Tray exit requested. Stopping LANShare server...")
        server.should_exit = True

    def on_restart():
        logger.info("Tray restart requested. Relaunching LANShare...")
        server.should_exit = True
        python_exe = sys.executable
        subprocess.Popen([python_exe, "-m", "server.main"], cwd=str(PROJECT_ROOT))

    # Initialize System Tray Manager
    tray_manager = TrayManager(
        port=port,
        lan_ip=lan_ip,
        storage_dir=STORAGE_DIR,
        log_file=LOG_FILE,
        on_exit_callback=on_exit,
        on_restart_callback=on_restart
    )

    try:
        tray_manager.start()
    except Exception as e:
        logger.warning(f"Could not initialize system tray: {e}")

    # Open browser if configured or requested via flag
    if args.open_browser or config.auto_open_browser:
        def open_browser_delayed():
            time.sleep(0.8)
            webbrowser.open(f"http://127.0.0.1:{port}")
        threading.Thread(target=open_browser_delayed, daemon=True).start()

    try:
        server.run()
    finally:
        tray_manager.stop()
        # Clean up PID file on exit
        if PID_FILE.exists():
            try:
                with open(PID_FILE, "r", encoding="utf-8") as f:
                    stored_pid = f.read().strip()
                if stored_pid == str(current_pid):
                    PID_FILE.unlink(missing_ok=True)
            except Exception:
                pass


if __name__ == "__main__":
    run_server()
