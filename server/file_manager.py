"""
File manager for LANShare.
Handles secure file & image saving, collision-resistant storage, streaming, sanitization, and path-traversal prevention.
"""
import os
import re
import uuid
import mimetypes
from pathlib import Path
from typing import Tuple, Dict, Any, Optional
import aiofiles
from fastapi import UploadFile, HTTPException

from .config import FILES_DIR, IMAGES_DIR, TEMP_DIR, ensure_directories, config
from .database import record_file, delete_file_record, get_file_by_id

# Common image extensions and MIME types
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".ico", ".tiff"}
IMAGE_MIME_TYPES = {
    "image/png", "image/jpeg", "image/gif", "image/webp", 
    "image/svg+xml", "image/bmp", "image/x-icon", "image/tiff"
}

# Windows reserved device names
WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"
}


def sanitize_filename(filename: str) -> str:
    """
    Sanitize an uploaded filename to prevent directory traversal and filesystem issues.
    Strips directory paths, removes null bytes, invalid characters, and handles Windows reserved names.
    """
    if not filename:
        return "unnamed_file"
        
    # Extract only the base name (remove path components)
    basename = Path(filename).name
    
    # Strip null bytes and control chars
    basename = "".join(c for c in basename if ord(c) >= 32 and c not in '<>:"/\\|?*')
    
    # Remove leading/trailing periods or spaces (problematic on Windows)
    basename = basename.strip(" .")
    
    if not basename:
        basename = "unnamed_file"
        
    # Check Windows reserved names
    stem = Path(basename).stem.upper()
    if stem in WINDOWS_RESERVED_NAMES:
        basename = f"safe_{basename}"
        
    # Limit length
    if len(basename) > 200:
        ext = Path(basename).suffix
        stem = Path(basename).stem[:190]
        basename = f"{stem}{ext}"
        
    return basename


def sanitize_rename(new_name: str, existing_name: str) -> str:
    """
    Sanitize a new filename during rename.
    If the user did not include an extension in new_name, preserve existing_name's extension.
    Ensures safe characters, lengths, and handles Windows reserved names.
    """
    cleaned = new_name.strip()
    if not cleaned:
        return existing_name
        
    existing_ext = Path(existing_name).suffix
    new_ext = Path(cleaned).suffix
    
    # If no extension was provided in the new name, preserve original extension
    if not new_ext and existing_ext:
        cleaned = f"{cleaned}{existing_ext}"
        
    return sanitize_filename(cleaned)


def is_image(filename: str, content_type: Optional[str] = None) -> bool:
    """Determine if a file is an image based on extension or MIME type."""
    ext = Path(filename).suffix.lower()
    if ext in IMAGE_EXTENSIONS:
        return True
    if content_type and content_type.lower() in IMAGE_MIME_TYPES:
        return True
    return False


def get_safe_target_path(stored_name: str, file_type: str) -> Path:
    """
    Resolve and verify that the target path is strictly within the allowed storage directory.
    Prevents path traversal vulnerabilities.
    """
    base_dir = IMAGES_DIR if file_type == "image" else FILES_DIR
    target_path = (base_dir / stored_name).resolve()
    
    # Ensure target_path is within base_dir
    try:
        target_path.relative_to(base_dir.resolve())
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid file path detected.")
        
    return target_path


async def save_uploaded_file(upload_file: UploadFile) -> Dict[str, Any]:
    """
    Stream an uploaded file to disk in chunks to avoid memory exhaustion,
    generate collision-resistant stored names, and record in database.
    """
    ensure_directories()
    
    original_name = sanitize_filename(upload_file.filename or "upload")
    file_ext = Path(original_name).suffix.lower()
    
    # Auto-detect mime type
    mime_type = upload_file.content_type
    if not mime_type or mime_type == "application/octet-stream":
        guessed_type, _ = mimetypes.guess_type(original_name)
        mime_type = guessed_type or "application/octet-stream"
        
    file_type = "image" if is_image(original_name, mime_type) else "file"
    
    # Generate unique storage ID and file name
    file_id = str(uuid.uuid4())
    stored_name = f"{file_id}{file_ext}"
    
    target_path = get_safe_target_path(stored_name, file_type)
    temp_path = TEMP_DIR / f"{file_id}.tmp"
    
    max_bytes = config.max_file_size_bytes()
    bytes_written = 0
    chunk_size = 1024 * 1024  # 1 MB chunk
    
    try:
        async with aiofiles.open(temp_path, "wb") as f_out:
            while chunk := await upload_file.read(chunk_size):
                bytes_written += len(chunk)
                if bytes_written > max_bytes:
                    raise HTTPException(
                        status_code=413, 
                        detail=f"File exceeds maximum allowed size of {config.max_file_size_mb} MB"
                    )
                await f_out.write(chunk)
                
        # Move temporary file to final storage destination
        temp_path.replace(target_path)
        
    except HTTPException:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        raise
    except Exception as e:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Failed to save upload: {str(e)}")
        
    # Record metadata in database
    return record_file(
        file_id=file_id,
        original_name=original_name,
        stored_name=stored_name,
        file_type=file_type,
        mime_type=mime_type,
        size_bytes=bytes_written
    )


def delete_file(file_id: str) -> bool:
    """Delete a file from disk and database."""
    file_info = delete_file_record(file_id)
    if not file_info:
        return False
        
    stored_name = file_info["stored_name"]
    file_type = file_info["file_type"]
    
    try:
        target_path = get_safe_target_path(stored_name, file_type)
        if target_path.exists():
            target_path.unlink(missing_ok=True)
        return True
    except Exception:
        return False


def purge_all_storage_files() -> int:
    """Delete all files and images from disk in storage/files/, storage/images/, and storage/temp/."""
    count = 0
    for folder in [FILES_DIR, IMAGES_DIR, TEMP_DIR]:
        if folder.exists():
            for item in folder.iterdir():
                if item.is_file() and item.name != ".gitkeep":
                    try:
                        item.unlink(missing_ok=True)
                        count += 1
                    except Exception:
                        pass
    return count

