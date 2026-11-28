"""
LANShare Update Checker & Manager.
Checks GitHub repository for new releases and commits, caches status,
and notifies connected clients in a non-intrusive manner.
"""
import os
import sys
import json
import time
import shutil
import asyncio
import logging
import subprocess
import urllib.request
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from pathlib import Path

from server import __version__
from server.config import config, PROJECT_ROOT

logger = logging.getLogger("lanshare.updater")

# In-memory cache for update check results
_cached_update_info: Optional[Dict[str, Any]] = None
_last_check_time: float = 0
CACHE_DURATION_SECONDS = 600  # 10 minutes


def get_current_git_commit() -> Optional[str]:
    """Retrieve the current local Git commit hash if in a Git repository."""
    git_dir = PROJECT_ROOT / ".git"
    if not git_dir.exists():
        return None
    try:
        res = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=3
        )
        if res.returncode == 0:
            return res.stdout.strip()
    except Exception:
        pass
    return None


def get_remote_git_commit(repo_url: Optional[str] = None) -> Optional[str]:
    """Check the latest remote commit on origin/main via git ls-remote."""
    try:
        cmd = ["git", "ls-remote", "origin", "-h", "refs/heads/main"]
        res = subprocess.run(
            cmd,
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=6
        )
        if res.returncode == 0 and res.stdout:
            lines = res.stdout.strip().splitlines()
            for line in lines:
                parts = line.split()
                if len(parts) >= 1:
                    return parts[0].strip()
    except Exception as e:
        logger.debug(f"Git ls-remote failed: {e}")
    return None


def parse_version_tuple(v_str: str):
    """Convert version string like 'v1.2.3' to tuple (1, 2, 3) for comparison."""
    import re
    cleaned = re.sub(r'^[vV]', '', v_str.strip())
    parts = []
    for part in cleaned.split('.'):
        digits = re.match(r'^\d+', part)
        if digits:
            parts.append(int(digits.group(0)))
        else:
            parts.append(0)
    return tuple(parts)


def check_github_releases(repo_slug: str) -> Optional[Dict[str, Any]]:
    """Query GitHub API for the latest release or tag."""
    url = f"https://api.github.com/repos/{repo_slug}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "LANShare-UpdateChecker",
            "Accept": "application/vnd.github.v3+json"
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                tag_name = data.get("tag_name", "").strip()
                return {
                    "latest_version": tag_name,
                    "html_url": data.get("html_url", f"https://github.com/{repo_slug}/releases"),
                    "name": data.get("name", tag_name),
                    "body": data.get("body", ""),
                    "published_at": data.get("published_at", "")
                }
    except urllib.error.HTTPError as e:
        # Fallback to tags endpoint if no releases are formally tagged
        if e.code == 404:
            try:
                tags_url = f"https://api.github.com/repos/{repo_slug}/tags"
                t_req = urllib.request.Request(
                    tags_url,
                    headers={
                        "User-Agent": "LANShare-UpdateChecker",
                        "Accept": "application/vnd.github.v3+json"
                    }
                )
                with urllib.request.urlopen(t_req, timeout=5) as t_resp:
                    if t_resp.status == 200:
                        tags_data = json.loads(t_resp.read().decode("utf-8"))
                        if tags_data and len(tags_data) > 0:
                            top_tag = tags_data[0]
                            t_name = top_tag.get("name", "")
                            return {
                                "latest_version": t_name,
                                "html_url": f"https://github.com/{repo_slug}/releases",
                                "name": t_name,
                                "body": "Latest tagged update available on GitHub.",
                                "published_at": ""
                            }
            except Exception:
                pass
    except Exception as e:
        logger.debug(f"GitHub API release check failed: {e}")
    return None


async def check_updates(force: bool = False) -> Dict[str, Any]:
    """
    Main asynchronous function to inspect if an update is available.
    Returns structured update metadata.
    """
    global _cached_update_info, _last_check_time
    now = time.time()

    if not force and _cached_update_info is not None and (now - _last_check_time) < CACHE_DURATION_SECONDS:
        return _cached_update_info

    current_ver = __version__
    repo_slug = getattr(config, "github_repo", "sudosanjam/LANShare")
    repo_url = f"https://github.com/{repo_slug}"

    result: Dict[str, Any] = {
        "check_enabled": config.check_for_updates,
        "update_available": False,
        "current_version": current_ver,
        "latest_version": current_ver,
        "current_commit": None,
        "latest_commit": None,
        "release_url": repo_url,
        "release_notes": "",
        "check_method": None,
        "last_checked": datetime.now(timezone.utc).isoformat(),
        "error": None
    }

    # If update checking is disabled in settings and this is not a manual force check, return early
    if not config.check_for_updates and not force:
        _cached_update_info = result
        _last_check_time = now
        return result

    def _sync_check():
        current_commit = get_current_git_commit()
        if current_commit:
            result["current_commit"] = current_commit[:7]
            # Try Git remote probe first
            remote_commit = get_remote_git_commit()
            if remote_commit:
                result["latest_commit"] = remote_commit[:7]
                result["check_method"] = "git"
                if remote_commit.lower() != current_commit.lower():
                    result["update_available"] = True
                    result["latest_version"] = f"commit {remote_commit[:7]}"
                    result["release_notes"] = "New commits are available on origin/main."
                else:
                    result["update_available"] = False
                    result["latest_version"] = current_ver
                    result["release_notes"] = "You are running the latest version."
                return result

        # Also check GitHub releases/tags
        rel_info = check_github_releases(repo_slug)
        if rel_info and rel_info.get("latest_version"):
            latest_v_str = rel_info["latest_version"]
            result["latest_version"] = latest_v_str
            result["release_url"] = rel_info.get("html_url", repo_url)
            result["release_notes"] = rel_info.get("body", "")
            result["check_method"] = "github_release"

            try:
                cur_tuple = parse_version_tuple(current_ver)
                latest_tuple = parse_version_tuple(latest_v_str)
                result["update_available"] = bool(latest_tuple > cur_tuple)
            except Exception:
                result["update_available"] = False

        return result

    try:
        # Run blocking checks in a thread to keep event loop responsive
        result = await asyncio.to_thread(_sync_check)
    except Exception as e:
        result["error"] = str(e)
        logger.warning(f"Error checking for updates: {e}")

    _cached_update_info = result
    _last_check_time = now
    return result


async def trigger_update_process() -> bool:
    """
    Launch the standalone updater in an interactive detached window.
    """
    update_exe = PROJECT_ROOT / "Update.exe"
    update_bat = PROJECT_ROOT / "scripts" / "update.bat"

    target_exe = None
    args = []

    if update_exe.exists():
        target_exe = str(update_exe)
    elif update_bat.exists():
        target_exe = "cmd.exe"
        args = ["/c", str(update_bat)]
    else:
        # Fallback to powershell update.ps1
        update_ps1 = PROJECT_ROOT / "scripts" / "update.ps1"
        if update_ps1.exists():
            target_exe = "powershell.exe"
            args = ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(update_ps1)]

    if not target_exe:
        return False

    try:
        if args:
            subprocess.Popen([target_exe] + args, cwd=str(PROJECT_ROOT), creationflags=subprocess.CREATE_NEW_CONSOLE)
        else:
            subprocess.Popen([target_exe], cwd=str(PROJECT_ROOT), creationflags=subprocess.CREATE_NEW_CONSOLE)
        return True
    except Exception as e:
        logger.error(f"Failed to launch updater: {e}")
        return False

