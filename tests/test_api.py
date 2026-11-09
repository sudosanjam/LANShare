"""
Unit and integration tests for LANShare REST API.
"""
import io
import pytest
from fastapi.testclient import TestClient

from server.app import app
from server.database import init_db
from server.config import ensure_directories

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_database():
    ensure_directories()
    init_db()
    yield


def test_status_endpoint():
    """Test server status and network reporting."""
    res = client.get("/api/status")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "online"
    assert "primary_ip" in data
    assert "local_url" in data
    assert "lan_url" in data
    assert "storage" in data


def test_text_crud_lifecycle():
    """Test creating, reading, updating, pinning, and deleting text notes."""
    # 1. Create text
    create_payload = {
        "title": "Nmap Command",
        "content": "nmap -sV -sC 192.168.1.1",
        "is_pinned": False
    }
    create_res = client.post("/api/texts", json=create_payload)
    assert create_res.status_code == 200
    text_data = create_res.json()
    assert text_data["title"] == "Nmap Command"
    assert text_data["content"] == "nmap -sV -sC 192.168.1.1"
    assert text_data["is_pinned"] == 0
    text_id = text_data["id"]

    # 2. Read single
    get_res = client.get(f"/api/texts/{text_id}")
    assert get_res.status_code == 200
    assert get_res.json()["id"] == text_id

    # 3. Read list
    list_res = client.get("/api/texts")
    assert list_res.status_code == 200
    items = list_res.json()
    assert any(item["id"] == text_id for item in items)

    # 4. Update & Pin text
    update_payload = {
        "title": "Nmap Quick Scan",
        "content": "nmap -sS -T4 192.168.1.1",
        "is_pinned": True
    }
    update_res = client.put(f"/api/texts/{text_id}", json=update_payload)
    assert update_res.status_code == 200
    updated = update_res.json()
    assert updated["title"] == "Nmap Quick Scan"
    assert updated["is_pinned"] == 1

    # 5. Delete text
    del_res = client.delete(f"/api/texts/{text_id}")
    assert del_res.status_code == 200

    # 6. Verify 404 after deletion
    get_after_del = client.get(f"/api/texts/{text_id}")
    assert get_after_del.status_code == 404


def test_shared_clipboard_lifecycle():
    """Test updating and clearing the shared clipboard."""
    # 1. Update clipboard
    clip_payload = {
        "content": "192.168.1.56",
        "content_type": "text"
    }
    res = client.post("/api/clipboard", json=clip_payload)
    assert res.status_code == 200
    data = res.json()
    assert data["content"] == "192.168.1.56"
    assert data["content_type"] == "text"

    # 2. Get clipboard
    get_res = client.get("/api/clipboard")
    assert get_res.status_code == 200
    assert get_res.json()["content"] == "192.168.1.56"

    # 3. Clear clipboard
    clear_res = client.delete("/api/clipboard")
    assert clear_res.status_code == 200
    assert clear_res.json()["content"] == ""


def test_file_upload_and_download():
    """Test file upload, metadata retrieval, streaming download, and deletion."""
    file_content = b"LANShare sample report contents for network testing."
    test_file = io.BytesIO(file_content)

    # 1. Upload file
    upload_res = client.post(
        "/api/upload",
        files={"file": ("network_report.txt", test_file, "text/plain")}
    )
    assert upload_res.status_code == 200
    file_info = upload_res.json()
    assert file_info["original_name"] == "network_report.txt"
    assert file_info["file_type"] == "file"
    assert file_info["size_bytes"] == len(file_content)
    file_id = file_info["id"]

    # 2. List files
    list_res = client.get("/api/files")
    assert list_res.status_code == 200
    assert any(f["id"] == file_id for f in list_res.json())

    # 3. Download file
    download_res = client.get(f"/api/files/{file_id}/download")
    assert download_res.status_code == 200
    assert download_res.content == file_content

    # 4. Delete file
    del_res = client.delete(f"/api/files/{file_id}")
    assert del_res.status_code == 200

    # 5. Verify deleted
    get_del = client.get(f"/api/files/{file_id}")
    assert get_del.status_code == 404


def test_image_upload_and_preview():
    """Test image upload, thumbnail classification, preview, and download."""
    # Minimal 1x1 transparent PNG bytes
    png_bytes = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00\x00"
        b"\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    test_image = io.BytesIO(png_bytes)

    upload_res = client.post(
        "/api/upload",
        files={"file": ("screenshot.png", test_image, "image/png")}
    )
    assert upload_res.status_code == 200
    img_info = upload_res.json()
    assert img_info["original_name"] == "screenshot.png"
    assert img_info["file_type"] == "image"
    img_id = img_info["id"]

    # Preview image
    prev_res = client.get(f"/api/images/{img_id}/preview")
    assert prev_res.status_code == 200
    assert prev_res.content == png_bytes

    # Cleanup
    client.delete(f"/api/files/{img_id}")


def test_file_and_image_rename_and_download():
    """Test renaming files/images and verifying that downloads use the renamed filename."""
    content = b"Renamed file content demonstration"
    upload_res = client.post(
        "/api/upload",
        files={"file": ("original_document.txt", io.BytesIO(content), "text/plain")}
    )
    assert upload_res.status_code == 200
    file_id = upload_res.json()["id"]

    # 1. Rename without specifying extension (should auto-preserve .txt)
    rename_res = client.patch(f"/api/files/{file_id}", json={"name": "custom_report_name"})
    assert rename_res.status_code == 200
    updated_info = rename_res.json()
    assert updated_info["original_name"] == "custom_report_name.txt"

    # 2. Check metadata endpoint
    meta_res = client.get(f"/api/files/{file_id}")
    assert meta_res.status_code == 200
    assert meta_res.json()["original_name"] == "custom_report_name.txt"

    # 3. Check download endpoint filename in Content-Disposition
    download_res = client.get(f"/api/files/{file_id}/download")
    assert download_res.status_code == 200
    assert download_res.content == content
    assert 'filename="custom_report_name.txt"' in download_res.headers.get("content-disposition", "")

    # 4. Rename with explicit new extension
    rename_res2 = client.put(f"/api/files/{file_id}/rename", json={"name": "final_archive.log"})
    assert rename_res2.status_code == 200
    assert rename_res2.json()["original_name"] == "final_archive.log"

    # Verify download with second renamed name
    download_res2 = client.get(f"/api/files/{file_id}/download")
    assert 'filename="final_archive.log"' in download_res2.headers.get("content-disposition", "")

    # Clean up
    client.delete(f"/api/files/{file_id}")


def test_manifest_and_favicon():
    """Verify that /manifest.json and /favicon.ico are served properly."""
    res_mf = client.get("/manifest.json")
    assert res_mf.status_code == 200
    assert "LANShare" in res_mf.text
    assert "icons" in res_mf.json()

    res_fav = client.get("/favicon.ico")
    assert res_fav.status_code == 200
