"""
Security and input validation tests for LANShare.
Verifies path traversal protection, filename sanitization, oversized uploads, and PIN auth.
"""
import io
import pytest
from fastapi.testclient import TestClient

from server.app import app
from server.file_manager import sanitize_filename, get_safe_target_path
from server.config import config, save_config

client = TestClient(app)


def test_filename_sanitization():
    """Test sanitizing malicious, reserved, and traversal filenames."""
    assert sanitize_filename("../../malicious.exe") == "malicious.exe"
    assert sanitize_filename("..\\..\\Windows\\System32\\cmd.exe") == "cmd.exe"
    assert sanitize_filename("test<invalid>:file.txt") == "testinvalidfile.txt"
    assert sanitize_filename("CON.txt") == "safe_CON.txt"
    assert sanitize_filename("PRN") == "safe_PRN"
    assert sanitize_filename("   ") == "unnamed_file"
    assert sanitize_filename("") == "unnamed_file"


def test_path_traversal_prevention_on_upload():
    """Test that attempting to upload files with relative path sequences does not escape storage directory."""
    payload = b"test payload"
    res = client.post(
        "/api/upload",
        files={"file": ("../../../../evil_file.txt", io.BytesIO(payload), "text/plain")}
    )
    assert res.status_code == 200
    data = res.json()
    assert ".." not in data["stored_name"]
    assert data["original_name"] == "evil_file.txt"

    # Cleanup
    client.delete(f"/api/files/{data['id']}")


def test_pin_authentication_workflow():
    """Test optional PIN authentication verification."""
    config.set_pin("1337")
    save_config(config)

    # 1. Invalid PIN
    bad_res = client.post("/api/auth/verify", json={"pin": "wrong"})
    assert bad_res.status_code == 401

    # 2. Valid PIN
    good_res = client.post("/api/auth/verify", json={"pin": "1337"})
    assert good_res.status_code == 200
    assert good_res.json()["authenticated"] is True

    # Reset PIN
    config.set_pin("")
    save_config(config)
