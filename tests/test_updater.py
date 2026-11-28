"""
Unit tests for LANShare update checker, API endpoints, and executable assets.
"""
import pytest
from pathlib import Path
from fastapi.testclient import TestClient

from server.app import app
from server.config import config, PROJECT_ROOT
from server.updater import parse_version_tuple, get_current_git_commit, check_updates

client = TestClient(app)


def test_version_tuple_parsing():
    """Verify semantic version string parsing."""
    assert parse_version_tuple("v1.0.0") == (1, 0, 0)
    assert parse_version_tuple("1.2.3") == (1, 2, 3)
    assert parse_version_tuple("v2.10.15") == (2, 10, 15)
    assert parse_version_tuple("v2.0.0") > parse_version_tuple("v1.9.9")
    assert parse_version_tuple("1.0.1") > parse_version_tuple("1.0.0")


def test_get_current_git_commit():
    """Verify that git commit hash is detected in this repo."""
    commit = get_current_git_commit()
    assert commit is not None
    assert len(commit) >= 7


@pytest.mark.asyncio
async def test_check_updates_structure():
    """Verify check_updates returns the proper dictionary structure."""
    info = await check_updates(force=True)
    assert isinstance(info, dict)
    assert "update_available" in info
    assert "current_version" in info
    assert "latest_version" in info
    assert "release_url" in info
    assert "last_checked" in info


def test_api_update_status_endpoint():
    """Verify GET /api/updates/status returns valid JSON structure."""
    res = client.get("/api/updates/status")
    assert res.status_code == 200
    data = res.json()
    assert "update_available" in data
    assert "current_version" in data


def test_api_update_check_endpoint():
    """Verify POST /api/updates/check triggers a fresh check."""
    res = client.post("/api/updates/check")
    assert res.status_code == 200
    data = res.json()
    assert "update_available" in data
    assert "current_version" in data


def test_update_settings_toggle():
    """Verify setting check_for_updates can be toggled via POST /api/settings."""
    # Turn off
    res = client.post("/api/settings", json={"check_for_updates": False})
    assert res.status_code == 200
    assert config.check_for_updates is False

    # Check status reflects it
    status_res = client.get("/api/status")
    assert status_res.status_code == 200
    assert status_res.json()["config"]["check_for_updates"] is False

    # Turn back on
    res2 = client.post("/api/settings", json={"check_for_updates": True})
    assert res2.status_code == 200
    assert config.check_for_updates is True


def test_updater_files_exist():
    """Verify Update.exe, scripts/update.bat, and scripts/update.ps1 are present."""
    assert (PROJECT_ROOT / "Update.exe").exists()
    assert (PROJECT_ROOT / "scripts" / "update.bat").exists()
    assert (PROJECT_ROOT / "scripts" / "update.ps1").exists()
    assert (PROJECT_ROOT / "scripts" / "UpdateLauncher.cs").exists()


def test_api_apply_update(monkeypatch):
    """Verify POST /api/updates/apply invokes the trigger function."""
    import server.app as app_module
    called = []

    async def mock_trigger():
        called.append(True)
        return True

    monkeypatch.setattr(app_module, "trigger_update_process", mock_trigger)
    res = client.post("/api/updates/apply")
    assert res.status_code == 200
    assert res.json()["status"] == "launched"
    assert len(called) == 1


@pytest.mark.asyncio
async def test_update_detection_logic(monkeypatch):
    """Test git remote commit comparison logic."""
    import server.updater as updater_module

    # When commits match: no update
    monkeypatch.setattr(updater_module, "get_current_git_commit", lambda: "abc1234567")
    monkeypatch.setattr(updater_module, "get_remote_git_commit", lambda repo_url=None: "abc1234567")
    info = await updater_module.check_updates(force=True)
    assert info["update_available"] is False
    assert "latest version" in info["release_notes"]

    # When commits differ: update available
    monkeypatch.setattr(updater_module, "get_remote_git_commit", lambda repo_url=None: "def9876543")
    info2 = await updater_module.check_updates(force=True)
    assert info2["update_available"] is True
    assert "def9876" in info2["latest_version"]

