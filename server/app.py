"""
FastAPI application for LANShare.
Implements REST API endpoints, WebSocket connection hub, file streaming, and static UI serving.
"""
import os
import sys
import time
import logging
from logging.handlers import RotatingFileHandler
from contextlib import asynccontextmanager
from typing import Optional, List, Dict, Any
from pathlib import Path

from fastapi import (
    FastAPI, WebSocket, WebSocketDisconnect, UploadFile, 
    File, Form, HTTPException, Depends, Query, Header, status
)
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import (
    config, save_config, PROJECT_ROOT, DATA_DIR, 
    LOG_FILE, WEB_DIR, ensure_directories, AppConfig
)
from .database import (
    init_db, get_all_texts, get_text_by_id, create_text, 
    update_text, delete_text, reorder_texts, get_clipboard, 
    update_clipboard, clear_clipboard, get_all_files, 
    get_file_by_id, rename_file_record, get_storage_stats, purge_all_texts,
    purge_all_files_records, purge_everything
)
from .file_manager import (
    save_uploaded_file, delete_file, get_safe_target_path,
    sanitize_rename, purge_all_storage_files
)
from .network import get_lan_info
from .websocket_manager import ws_manager
from .cleanup import cleanup_loop, run_retention_cleanup
from .updater import check_updates, trigger_update_process
from server import __version__

# Setup logging
ensure_directories()
logger = logging.getLogger("lanshare")
logger.setLevel(logging.INFO)

# Log formatter
formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s")

# File handler with rotation (5MB, 3 backups)
file_handler = RotatingFileHandler(str(LOG_FILE), maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8")
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

# Ensure sys.stdout and sys.stderr are valid when running under pythonw.exe
if sys.stdout is None:
    try:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    except Exception:
        pass
if sys.stderr is None:
    try:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    except Exception:
        pass

# Console handler
if sys.stdout is not None:
    try:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    except Exception:
        pass

SERVER_START_TIME = time.time()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup and shutdown routines."""
    ensure_directories()
    init_db()
    
    lan_info = get_lan_info(config.port)
    logger.info("=" * 60)
    logger.info("LANShare server starting up...")
    logger.info(f"Local Access: {lan_info['local_url']}")
    logger.info(f"LAN Access:   {lan_info['lan_url']}")
    logger.info(f"Root Directory: {PROJECT_ROOT}")
    logger.info("=" * 60)
    
    # Start retention cleanup task in background
    import asyncio
    cleanup_task = asyncio.create_task(cleanup_loop())
    
    # Startup update check (runs non-intrusively in background)
    async def startup_update_check():
        try:
            await asyncio.sleep(2.0)
            if config.check_for_updates:
                update_info = await check_updates(force=True)
                if update_info.get("update_available"):
                    logger.info(f"Update available: {update_info.get('latest_version')} (current: {__version__})")
                    await ws_manager.broadcast("update_available", update_info)
        except Exception as e:
            logger.debug(f"Startup update check failed: {e}")

    update_task = asyncio.create_task(startup_update_check())
    
    yield
    
    # Graceful shutdown
    logger.info("LANShare server shutting down...")
    cleanup_task.cancel()
    update_task.cancel()
    try:
        await cleanup_task
    except asyncio.CancelledError:
        pass
    logger.info("LANShare server stopped.")


app = FastAPI(
    title="LANShare",
    description="Privacy-focused local network sharing utility",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware for LAN accessibility
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# No-cache middleware for web assets to prevent stale browser caching
@app.middleware("http")
async def add_no_cache_headers(request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.endswith((".css", ".js", ".html", ".ico", ".png", ".jpg", ".svg", ".json")):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


# ==========================================
# Pydantic Request Models
# ==========================================

class TextCreateRequest(BaseModel):
    title: str = Field(default="", max_length=200)
    content: str = Field(default="")
    is_pinned: bool = Field(default=False)
    client_id: Optional[str] = None


class TextUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    content: Optional[str] = None
    is_pinned: Optional[bool] = None
    order_index: Optional[int] = None
    client_id: Optional[str] = None


class TextReorderRequest(BaseModel):
    ordered_ids: List[str]


class ClipboardUpdateRequest(BaseModel):
    content: str = Field(default="")
    content_type: str = Field(default="text")
    image_file_id: Optional[str] = None
    client_id: Optional[str] = None


class VerifyPinRequest(BaseModel):
    pin: str


class SettingsUpdateRequest(BaseModel):
    retention_hours: Optional[int] = None
    max_file_size_mb: Optional[int] = None
    theme: Optional[str] = None
    pin_enabled: Optional[bool] = None
    pin: Optional[str] = None
    auto_open_browser: Optional[bool] = None
    check_for_updates: Optional[bool] = None


class PurgeRequest(BaseModel):
    clear_texts: bool = Field(default=True)
    clear_files: bool = Field(default=True)
    clear_clipboard: bool = Field(default=True)
    client_id: Optional[str] = None


class FileRenameRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    client_id: Optional[str] = None



# ==========================================
# API Routes: Server Status & Network
# ==========================================

@app.get("/api/status")
async def get_server_status():
    """Return operational status, LAN IP addresses, storage stats, and active device count."""
    lan_info = get_lan_info(config.port)
    storage_stats = get_storage_stats()
    uptime = int(time.time() - SERVER_START_TIME)
    
    return {
        "status": "online",
        "uptime_seconds": uptime,
        "primary_ip": lan_info["primary_ip"],
        "local_url": lan_info["local_url"],
        "lan_url": lan_info["lan_url"],
        "all_urls": lan_info["all_urls"],
        "port": config.port,
        "device_count": ws_manager.get_device_count(),
        "devices": ws_manager.get_connected_devices(),
        "storage": storage_stats,
        "pin_required": config.pin_enabled,
        "config": {
            "max_file_size_mb": config.max_file_size_mb,
            "retention_hours": config.retention_hours,
            "theme": config.theme,
            "auto_open_browser": config.auto_open_browser,
            "check_for_updates": config.check_for_updates,
            "version": __version__
        }
    }


@app.get("/api/devices")
async def get_devices():
    """Return list of currently connected devices."""
    return {
        "device_count": ws_manager.get_device_count(),
        "devices": ws_manager.get_connected_devices()
    }


# ==========================================
# API Routes: Shared Text Sections
# ==========================================

@app.get("/api/texts")
async def list_texts(search: Optional[str] = None):
    """Retrieve all text scratchpad entries."""
    return get_all_texts(search=search)


@app.post("/api/texts")
async def create_new_text(req: TextCreateRequest):
    """Create a new text entry and broadcast event."""
    title = req.title.strip() or "Untitled Note"
    item = create_text(title=title, content=req.content, is_pinned=req.is_pinned)
    logger.info(f"Created text note: '{title}' [ID: {item['id']}]")
    
    await ws_manager.broadcast("text_created", item, exclude_client_id=req.client_id)
    return item


@app.get("/api/texts/{text_id}")
async def get_single_text(text_id: str):
    """Get a single text entry."""
    item = get_text_by_id(text_id)
    if not item:
        raise HTTPException(status_code=404, detail="Text note not found")
    return item


@app.put("/api/texts/{text_id}")
async def update_existing_text(text_id: str, req: TextUpdateRequest):
    """Update a text note and broadcast real-time mutation."""
    item = update_text(
        text_id=text_id,
        title=req.title,
        content=req.content,
        is_pinned=req.is_pinned,
        order_index=req.order_index
    )
    if not item:
        raise HTTPException(status_code=404, detail="Text note not found")
        
    await ws_manager.broadcast("text_updated", item, exclude_client_id=req.client_id)
    return item


@app.delete("/api/texts/{text_id}")
async def delete_existing_text(text_id: str, client_id: Optional[str] = Query(None)):
    """Delete a text note and broadcast removal."""
    success = delete_text(text_id)
    if not success:
        raise HTTPException(status_code=404, detail="Text note not found")
        
    logger.info(f"Deleted text note [ID: {text_id}]")
    await ws_manager.broadcast("text_deleted", {"id": text_id}, exclude_client_id=client_id)
    return {"status": "success", "id": text_id}


@app.post("/api/texts/reorder")
async def reorder_text_list(req: TextReorderRequest, client_id: Optional[str] = Query(None)):
    """Update order of text notes and broadcast change."""
    reorder_texts(req.ordered_ids)
    await ws_manager.broadcast("text_reordered", {"ordered_ids": req.ordered_ids}, exclude_client_id=client_id)
    return {"status": "success"}


# ==========================================
# API Routes: Shared Clipboard
# ==========================================

@app.get("/api/clipboard")
async def get_shared_clipboard():
    """Retrieve current shared clipboard state."""
    return get_clipboard()


@app.post("/api/clipboard")
async def set_shared_clipboard(req: ClipboardUpdateRequest):
    """Update shared clipboard content and broadcast to peers."""
    item = update_clipboard(
        content=req.content,
        content_type=req.content_type,
        image_file_id=req.image_file_id
    )
    logger.info(f"Clipboard updated ({req.content_type})")
    await ws_manager.broadcast("clipboard_updated", item, exclude_client_id=req.client_id)
    return item


@app.delete("/api/clipboard")
async def clear_shared_clipboard(client_id: Optional[str] = Query(None)):
    """Clear shared clipboard and broadcast to peers."""
    item = clear_clipboard()
    logger.info("Clipboard cleared")
    await ws_manager.broadcast("clipboard_cleared", item, exclude_client_id=client_id)
    return item


# ==========================================
# API Routes: File & Image Upload & Download
# ==========================================

@app.post("/api/upload")
async def upload_file(
    file: UploadFile = File(...),
    client_id: Optional[str] = Form(None)
):
    """Upload a file or image with streaming chunk storage and broadcast event."""
    file_info = await save_uploaded_file(file)
    logger.info(f"File uploaded: {file_info['original_name']} ({file_info['size_bytes']} bytes, {file_info['file_type']})")
    
    event_type = "image_uploaded" if file_info["file_type"] == "image" else "file_uploaded"
    await ws_manager.broadcast(event_type, file_info, exclude_client_id=client_id)
    return file_info


@app.get("/api/files")
async def list_files(
    file_type: Optional[str] = None,
    search: Optional[str] = None
):
    """Retrieve list of files or images."""
    return get_all_files(file_type=file_type, search=search)


@app.get("/api/files/{file_id}")
async def get_file_metadata(file_id: str):
    """Get metadata for a single file or image."""
    file_info = get_file_by_id(file_id)
    if not file_info:
        raise HTTPException(status_code=404, detail="File not found")
    return file_info


@app.get("/api/files/{file_id}/download")
async def download_file(file_id: str):
    """Stream download a file with original filename."""
    file_info = get_file_by_id(file_id)
    if not file_info:
        raise HTTPException(status_code=404, detail="File not found")
        
    target_path = get_safe_target_path(file_info["stored_name"], file_info["file_type"])
    if not target_path.exists():
        raise HTTPException(status_code=404, detail="File content missing on disk")
        
    return FileResponse(
        path=str(target_path),
        filename=file_info["original_name"],
        media_type=file_info["mime_type"],
        content_disposition_type="attachment"
    )


@app.get("/api/images/{file_id}/preview")
async def preview_image(file_id: str):
    """Serve image for inline preview."""
    file_info = get_file_by_id(file_id)
    if not file_info or file_info["file_type"] != "image":
        raise HTTPException(status_code=404, detail="Image not found")
        
    target_path = get_safe_target_path(file_info["stored_name"], "image")
    if not target_path.exists():
        raise HTTPException(status_code=404, detail="Image content missing on disk")
        
    return FileResponse(
        path=str(target_path),
        media_type=file_info["mime_type"],
        content_disposition_type="inline"
    )


@app.delete("/api/files/{file_id}")
async def delete_existing_file(file_id: str, client_id: Optional[str] = Query(None)):
    """Delete a file or image from disk and database, and broadcast removal."""
    file_info = get_file_by_id(file_id)
    if not file_info:
        raise HTTPException(status_code=404, detail="File not found")
        
    success = delete_file(file_id)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to delete file")
        
    logger.info(f"File deleted: {file_info['original_name']} [ID: {file_id}]")
    await ws_manager.broadcast("file_deleted", {"id": file_id, "file_type": file_info["file_type"]}, exclude_client_id=client_id)
    return {"status": "success", "id": file_id}


@app.patch("/api/files/{file_id}")
@app.put("/api/files/{file_id}/rename")
async def rename_existing_file(file_id: str, req: FileRenameRequest):
    """Rename a file or image, update metadata in database, and broadcast real-time event."""
    file_info = get_file_by_id(file_id)
    if not file_info:
        raise HTTPException(status_code=404, detail="File not found")
        
    sanitized_name = sanitize_rename(req.name, file_info["original_name"])
    updated_file = rename_file_record(file_id, sanitized_name)
    if not updated_file:
        raise HTTPException(status_code=500, detail="Failed to update file record")
        
    logger.info(f"File renamed: '{file_info['original_name']}' -> '{updated_file['original_name']}' [ID: {file_id}]")
    await ws_manager.broadcast("file_renamed", updated_file, exclude_client_id=req.client_id)
    return updated_file


# ==========================================
# API Routes: Authentication & Settings
# ==========================================

@app.post("/api/auth/verify")
async def verify_pin(req: VerifyPinRequest):
    """Verify PIN for optional LAN authentication."""
    valid = config.verify_pin(req.pin)
    if not valid:
        raise HTTPException(status_code=401, detail="Invalid PIN")
    return {"status": "success", "authenticated": True}


@app.post("/api/settings")
async def update_settings(req: SettingsUpdateRequest):
    """Update server configuration."""
    global config
    if req.retention_hours is not None:
        config.retention_hours = req.retention_hours
    if req.max_file_size_mb is not None:
        config.max_file_size_mb = req.max_file_size_mb
    if req.theme is not None:
        config.theme = req.theme
    if req.auto_open_browser is not None:
        config.auto_open_browser = req.auto_open_browser
    if req.check_for_updates is not None:
        config.check_for_updates = req.check_for_updates
    if req.pin is not None:
        config.set_pin(req.pin)
    elif req.pin_enabled is not None:
        config.pin_enabled = req.pin_enabled
        
    save_config(config)
    logger.info("Configuration updated")
    
    # Broadcast status change to update connected clients
    await ws_manager.broadcast("settings_updated", {
        "retention_hours": config.retention_hours,
        "max_file_size_mb": config.max_file_size_mb,
        "theme": config.theme,
        "pin_required": config.pin_enabled,
        "check_for_updates": config.check_for_updates
    })
    return {"status": "success"}


@app.post("/api/purge")
async def purge_data(req: PurgeRequest):
    """Purge all or selected shared data (texts, files, images, clipboard) with live peer broadcast."""
    purged = {}
    
    if req.clear_texts:
        count = purge_all_texts()
        purged["texts"] = count
        await ws_manager.broadcast("texts_purged", {}, exclude_client_id=req.client_id)
        
    if req.clear_files:
        db_count = purge_all_files_records()
        disk_count = purge_all_storage_files()
        purged["files"] = db_count
        purged["disk_files"] = disk_count
        await ws_manager.broadcast("files_purged", {}, exclude_client_id=req.client_id)
        
    if req.clear_clipboard:
        clear_clipboard()
        purged["clipboard"] = True
        await ws_manager.broadcast("clipboard_cleared", {"content": "", "content_type": "text", "image_file_id": None}, exclude_client_id=req.client_id)

    logger.info(f"Data purge executed: {purged}")
    return {"status": "success", "purged": purged}



# ==========================================
# WebSocket Endpoint
# ==========================================

@app.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    client_id: Optional[str] = Query(None),
    device_name: Optional[str] = Query(None)
):
    """Real-time bidirectional WebSocket connection handler."""
    client_ip = websocket.client.host if websocket.client else "unknown"
    cid = client_id or f"client_{int(time.time()*1000)}"
    dname = device_name or f"Device-{cid[-4:]}"
    
    conn = await ws_manager.connect(websocket, cid, dname, client_ip)
    
    # Send initial state snapshot and connection confirmation
    try:
        lan_info = get_lan_info(config.port)
        await websocket.send_json({
            "type": "connection_established",
            "data": {
                "client_id": cid,
                "device_name": dname,
                "server_time": time.time(),
                "lan_info": lan_info,
                "device_count": ws_manager.get_device_count(),
                "devices": ws_manager.get_connected_devices(),
                "storage": get_storage_stats()
            }
        })
        
        while True:
            data = await websocket.receive_json()
            event_type = data.get("type")
            payload = data.get("data", {})
            
            if event_type == "ping":
                await websocket.send_json({"type": "pong", "data": {"timestamp": time.time()}})
            elif event_type == "update_device_name":
                new_name = payload.get("device_name")
                if new_name:
                    await ws_manager.update_device_name(cid, new_name)
                    
    except WebSocketDisconnect:
        await ws_manager.disconnect(cid)
    except Exception as e:
        logger.warning(f"WebSocket error for {cid}: {e}")
        await ws_manager.disconnect(cid)


# ==========================================
# API Routes: Updates & Versioning
# ==========================================

@app.get("/api/updates/status")
async def get_update_status():
    """Return cached or latest update status."""
    return await check_updates(force=False)


@app.post("/api/updates/check")
async def check_for_updates_now():
    """Force check GitHub for updates."""
    info = await check_updates(force=True)
    if info.get("update_available"):
        await ws_manager.broadcast("update_available", info)
    return info


@app.post("/api/updates/apply")
async def apply_update():
    """Launch the updater in an interactive background process."""
    launched = await trigger_update_process()
    if not launched:
        raise HTTPException(status_code=500, detail="Could not trigger update launcher. Run Update.exe or scripts\\update.bat manually.")
    return {"status": "launched", "message": "LANShare Updater has been launched."}


# ==========================================
# Static Frontend Serving
# ==========================================

# Mount the web/ static UI directory with no-cache headers for fresh asset delivery
class NoCacheStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response

@app.get("/favicon.ico", include_in_schema=False)
async def get_favicon():
    fav = WEB_DIR / "assets" / "favicon.ico"
    if fav.exists():
        return FileResponse(fav, media_type="image/x-icon")
    fav_root = WEB_DIR / "favicon.ico"
    if fav_root.exists():
        return FileResponse(fav_root, media_type="image/x-icon")
    return JSONResponse(status_code=404, content={"detail": "Not found"})


@app.get("/manifest.json", include_in_schema=False)
async def get_manifest():
    mf = WEB_DIR / "manifest.json"
    if mf.exists():
        return FileResponse(mf, media_type="application/manifest+json")
    return JSONResponse(status_code=404, content={"detail": "Not found"})


if WEB_DIR.exists():
    app.mount("/", NoCacheStaticFiles(directory=str(WEB_DIR), html=True), name="web")
