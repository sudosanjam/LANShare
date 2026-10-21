"""
Database management module for LANShare using SQLite with WAL mode.
Stores text scratchpad entries, shared clipboard state, and file metadata.
"""
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from .config import DB_FILE, ensure_directories


def get_db_connection() -> sqlite3.Connection:
    """Create a connection to the SQLite database with row factory and WAL mode."""
    ensure_directories()
    conn = sqlite3.connect(str(DB_FILE), timeout=20.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def init_db():
    """Initialize database tables and indexes."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        # Text entries table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS texts (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                is_pinned INTEGER NOT NULL DEFAULT 0,
                order_index INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_texts_order ON texts(is_pinned DESC, order_index ASC, updated_at DESC);")
        
        # Shared Clipboard table (single active row or last updated)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS clipboard (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                content TEXT,
                content_type TEXT NOT NULL DEFAULT 'text',
                image_file_id TEXT,
                updated_at TEXT NOT NULL
            );
        """)
        
        # Files and Images metadata table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS files (
                id TEXT PRIMARY KEY,
                original_name TEXT NOT NULL,
                stored_name TEXT NOT NULL,
                file_type TEXT NOT NULL DEFAULT 'file',
                mime_type TEXT NOT NULL DEFAULT 'application/octet-stream',
                size_bytes INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_files_created ON files(created_at DESC);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_files_type ON files(file_type, created_at DESC);")

        # Initialize clipboard row if empty
        cursor.execute("SELECT id FROM clipboard WHERE id = 1;")
        if not cursor.fetchone():
            now = datetime.now(timezone.utc).isoformat()
            cursor.execute(
                "INSERT INTO clipboard (id, content, content_type, image_file_id, updated_at) VALUES (1, '', 'text', NULL, ?);",
                (now,)
            )
            
        conn.commit()


# ==========================================
# Text Section Operations
# ==========================================

def get_all_texts(search: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieve all text scratchpad entries, ordered by pinned first, then order_index / updated_at."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if search:
            query = """
                SELECT * FROM texts 
                WHERE title LIKE ? OR content LIKE ?
                ORDER BY is_pinned DESC, order_index ASC, updated_at DESC
            """
            wildcard = f"%{search}%"
            cursor.execute(query, (wildcard, wildcard))
        else:
            query = """
                SELECT * FROM texts 
                ORDER BY is_pinned DESC, order_index ASC, updated_at DESC
            """
            cursor.execute(query)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]


def get_text_by_id(text_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve a single text entry by ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM texts WHERE id = ?", (text_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def create_text(title: str, content: str, is_pinned: bool = False) -> Dict[str, Any]:
    """Create a new text scratchpad entry."""
    now = datetime.now(timezone.utc).isoformat()
    text_id = str(uuid.uuid4())
    
    with get_db_connection() as conn:
        cursor = conn.cursor()
        # Find highest order_index to place at end of list
        cursor.execute("SELECT COALESCE(MAX(order_index), 0) + 1 FROM texts;")
        next_order = cursor.fetchone()[0]
        
        cursor.execute("""
            INSERT INTO texts (id, title, content, is_pinned, order_index, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (text_id, title, content, 1 if is_pinned else 0, next_order, now, now))
        conn.commit()
        
    return get_text_by_id(text_id)


def update_text(text_id: str, title: Optional[str] = None, content: Optional[str] = None, 
                is_pinned: Optional[bool] = None, order_index: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Update an existing text entry."""
    existing = get_text_by_id(text_id)
    if not existing:
        return None
        
    now = datetime.now(timezone.utc).isoformat()
    new_title = title if title is not None else existing["title"]
    new_content = content if content is not None else existing["content"]
    new_pinned = (1 if is_pinned else 0) if is_pinned is not None else existing["is_pinned"]
    new_order = order_index if order_index is not None else existing["order_index"]
    
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE texts 
            SET title = ?, content = ?, is_pinned = ?, order_index = ?, updated_at = ?
            WHERE id = ?
        """, (new_title, new_content, new_pinned, new_order, now, text_id))
        conn.commit()
        
    return get_text_by_id(text_id)


def delete_text(text_id: str) -> bool:
    """Delete a text entry by ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM texts WHERE id = ?", (text_id,))
        conn.commit()
        return cursor.rowcount > 0


def reorder_texts(ordered_ids: List[str]) -> bool:
    """Update order_index for a list of text IDs."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        for idx, text_id in enumerate(ordered_ids):
            cursor.execute("UPDATE texts SET order_index = ? WHERE id = ?", (idx, text_id))
        conn.commit()
    return True


# ==========================================
# Clipboard Operations
# ==========================================

def get_clipboard() -> Dict[str, Any]:
    """Get the current shared clipboard content."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM clipboard WHERE id = 1;")
        row = cursor.fetchone()
        if row:
            return dict(row)
        return {
            "id": 1,
            "content": "",
            "content_type": "text",
            "image_file_id": None,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }


def update_clipboard(content: str, content_type: str = "text", image_file_id: Optional[str] = None) -> Dict[str, Any]:
    """Update the shared clipboard content (text or image)."""
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO clipboard (id, content, content_type, image_file_id, updated_at)
            VALUES (1, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                content = excluded.content,
                content_type = excluded.content_type,
                image_file_id = excluded.image_file_id,
                updated_at = excluded.updated_at;
        """, (content, content_type, image_file_id, now))
        conn.commit()
    return get_clipboard()


def clear_clipboard() -> Dict[str, Any]:
    """Clear the shared clipboard."""
    return update_clipboard("", "text", None)


# ==========================================
# Files and Images Operations
# ==========================================

def record_file(file_id: str, original_name: str, stored_name: str, 
                file_type: str, mime_type: str, size_bytes: int) -> Dict[str, Any]:
    """Record metadata for an uploaded file or image."""
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO files (id, original_name, stored_name, file_type, mime_type, size_bytes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (file_id, original_name, stored_name, file_type, mime_type, size_bytes, now))
        conn.commit()
    return get_file_by_id(file_id)


def get_file_by_id(file_id: str) -> Optional[Dict[str, Any]]:
    """Get metadata for a specific file by ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM files WHERE id = ?", (file_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def get_all_files(file_type: Optional[str] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieve list of files or images, sorted newest first."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM files WHERE 1=1"
        params = []
        
        if file_type:
            query += " AND file_type = ?"
            params.append(file_type)
            
        if search:
            query += " AND original_name LIKE ?"
            params.append(f"%{search}%")
            
        query += " ORDER BY created_at DESC"
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]


def rename_file_record(file_id: str, new_name: str) -> Optional[Dict[str, Any]]:
    """Update the original_name of a file or image record in the database."""
    file_info = get_file_by_id(file_id)
    if not file_info:
        return None
        
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE files SET original_name = ? WHERE id = ?", (new_name, file_id))
        conn.commit()
        
    return get_file_by_id(file_id)


def delete_file_record(file_id: str) -> Optional[Dict[str, Any]]:
    """Delete a file metadata record from database and return its previous info."""
    file_info = get_file_by_id(file_id)
    if not file_info:
        return None
        
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM files WHERE id = ?", (file_id,))
        conn.commit()
        
    return file_info


def get_expired_files(retention_hours: int) -> List[Dict[str, Any]]:
    """Find files older than retention_hours."""
    if retention_hours <= 0:
        return []
        
    from datetime import timedelta
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=retention_hours)).isoformat()
    
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM files WHERE created_at < ?", (cutoff,))
        rows = cursor.fetchall()
        return [dict(row) for row in rows]


def get_storage_stats() -> Dict[str, Any]:
    """Compute total storage stats (file count, image count, text count, total bytes)."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*), COALESCE(SUM(size_bytes), 0) FROM files WHERE file_type = 'file';")
        file_count, file_bytes = cursor.fetchone()
        
        cursor.execute("SELECT COUNT(*), COALESCE(SUM(size_bytes), 0) FROM files WHERE file_type = 'image';")
        image_count, image_bytes = cursor.fetchone()
        
        cursor.execute("SELECT COUNT(*) FROM texts;")
        text_count = cursor.fetchone()[0]
        
        return {
            "text_count": text_count,
            "file_count": file_count,
            "file_bytes": file_bytes,
            "image_count": image_count,
            "image_bytes": image_bytes,
            "total_bytes": file_bytes + image_bytes
        }


def purge_all_texts() -> int:
    """Delete all text entries from SQLite."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM texts;")
        conn.commit()
        return cursor.rowcount


def purge_all_files_records() -> int:
    """Delete all file and image metadata records from SQLite."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM files;")
        conn.commit()
        return cursor.rowcount


def purge_everything() -> Dict[str, Any]:
    """Purge all texts, files, and clear clipboard."""
    deleted_texts = purge_all_texts()
    deleted_files = purge_all_files_records()
    clear_clipboard()
    return {
        "deleted_texts": deleted_texts,
        "deleted_files": deleted_files
    }

