import os
import platform
import shutil
import string
from datetime import datetime
from pathlib import Path

from flask import render_template

from gopro_plus.web.index import get_index_summary
from gopro_plus.web.state import (
    DOWNLOAD_DIR,
    build_location_label,
    get_client,
    get_download_dir,
    load_settings,
    state,
)
from gopro_plus.web.tracker import get_download_tracker_summary, load_download_verification


def get_browser_roots() -> list:
    roots = []
    seen_paths: set = set()

    def add_root(path_value, label=None):
        candidate = Path(path_value)
        if not candidate.exists():
            return
        resolved = str(candidate.resolve())
        if resolved in seen_paths:
            return
        seen_paths.add(resolved)
        roots.append({"label": label or build_location_label(resolved), "path": resolved})

    if platform.system() == "Windows":
        for drive_letter in string.ascii_uppercase:
            drive_path = f"{drive_letter}:\\"
            if Path(drive_path).exists():
                add_root(drive_path, f"{drive_letter}:\\")
        return roots

    add_root("/", "Root /")

    docker_desktop_candidates = [
        "/run/desktop/mnt/host",
        "/host_mnt",
        "/mnt/host",
        "/mnt",
        "/var/lib/docker/volumes",
        "/mnt/wsl",
    ]
    for candidate in docker_desktop_candidates:
        add_root(candidate)

    for base_path in ("/run/desktop/mnt/host", "/host_mnt", "/mnt"):
        candidate = Path(base_path)
        if not candidate.exists() or not candidate.is_dir():
            continue
        for child in sorted(candidate.iterdir()):
            if child.is_dir() and len(child.name) == 1 and child.name.lower() in string.ascii_lowercase:
                add_root(child, f"{child.name.upper()}:\\")

    for drive_letter in ("c", "d"):
        for path_value in (
            f"/mnt/{drive_letter}",
            f"/run/desktop/mnt/host/{drive_letter}",
            f"/host_mnt/{drive_letter}",
        ):
            add_root(path_value, f"{drive_letter.upper()}:\\")

    return roots


def detect_docker_status() -> dict:
    socket_available = Path("/var/run/docker.sock").exists() or bool(os.environ.get("DOCKER_HOST"))
    in_container = Path("/.dockerenv").exists()

    if socket_available:
        mount_note = "Docker API access is available."
    elif in_container:
        mount_note = "Running inside Docker. Mount the host socket for container controls."
    else:
        mount_note = "Running locally without Docker socket access."

    return {
        "socket_available": socket_available,
        "in_container": in_container,
        "mount_note": mount_note,
    }


def get_disk_usage(path_value) -> dict:
    try:
        usage = shutil.disk_usage(path_value)
    except (OSError, FileNotFoundError, PermissionError):
        usage = shutil.disk_usage(str(DOWNLOAD_DIR))

    total_gb = round(usage.total / (1024**3), 2)
    used_gb = round(usage.used / (1024**3), 2)
    free_gb = round(usage.free / (1024**3), 2)
    percent = round((usage.used / usage.total) * 100) if usage.total else 0
    return {
        "total_gb": total_gb,
        "used_gb": used_gb,
        "free_gb": free_gb,
        "percent": percent,
    }


def list_downloads() -> list:
    download_dir = get_download_dir()
    files = []
    for f in sorted(download_dir.glob("*.zip"), key=lambda x: x.stat().st_mtime, reverse=True):
        stats = f.stat()
        files.append(
            {
                "name": f.name,
                "size_mb": round(stats.st_size / 1024 / 1024, 2),
                "modified": datetime.fromtimestamp(stats.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
    return files


def group_downloads_by_date() -> list:
    groups: dict = {}
    for f in list_downloads():
        date_key = f["modified"][:10]
        if date_key not in groups:
            groups[date_key] = {"date": date_key, "files": [], "count": 0, "size_mb": 0.0}
        groups[date_key]["files"].append(f)
        groups[date_key]["count"] += 1
        groups[date_key]["size_mb"] = round(groups[date_key]["size_mb"] + f["size_mb"], 2)
    return sorted(groups.values(), key=lambda g: g["date"], reverse=True)


def get_root_paths() -> list:
    return get_browser_roots()


def list_folders_at_path(folder_path: str) -> dict:
    try:
        target_path = Path(folder_path).expanduser().resolve()

        if not target_path.exists():
            return {"error": f"Path does not exist: {folder_path}"}

        if not target_path.is_dir():
            return {"error": f"Path is not a directory: {folder_path}"}

        folders = []
        try:
            for item in sorted(target_path.iterdir()):
                if item.is_dir():
                    folders.append({"name": item.name, "path": str(item)})
        except (PermissionError, OSError):
            return {"error": f"Permission denied: {folder_path}"}

        parent_path = None
        if target_path.parent != target_path:
            parent_path = str(target_path.parent)

        return {
            "current_path": str(target_path),
            "parent_path": parent_path,
            "folders": folders,
            "is_root": target_path.parent == target_path,
        }
    except Exception as exc:
        return {"error": f"Error reading path: {exc}"}


def build_dashboard(downloads, media_pages=None) -> dict:
    from gopro_plus.web.state import load_manifest as _load_manifest

    manifest = _load_manifest()
    downloaded_ids = manifest.get("downloaded_ids", [])
    media_pages = media_pages or {}
    download_size_mb = round(sum(item["size_mb"] for item in downloads), 2) if downloads else 0

    return {
        "download_count": len(downloads),
        "download_size_mb": download_size_mb,
        "active_tasks": 1 if media_pages else 0,
        "media_pages_loaded": len(media_pages),
        "downloaded_ids": len(downloaded_ids),
    }


def build_page_context(start_page=1, pages=1, per_page=15, media_pages=None) -> dict:
    client = get_client()
    downloads = list_downloads()
    download_path = state.get("download_path", str(DOWNLOAD_DIR))
    dashboard = build_dashboard(downloads, media_pages)
    storage = get_disk_usage(download_path)

    return {
        "auth_token": state.get("auth_token", ""),
        "user_id": state.get("user_id", ""),
        "download_path": download_path,
        "is_valid": bool(client and client.validate()),
        "start_page": start_page,
        "pages": pages,
        "per_page": per_page,
        "media_pages": media_pages or {},
        "downloads": downloads,
        "dashboard": dashboard,
        "storage": storage,
        "browser_roots": get_browser_roots(),
        "approved_locations": state.get("approved_locations", load_settings().get("approved_locations", [])),
        "docker_status": detect_docker_status(),
        "recent_activity": state.get("activity", []),
        "date_groups": group_downloads_by_date(),
        "media_index_summary": get_index_summary(),
        "download_tracker": get_download_tracker_summary(),
        "download_verification": load_download_verification(),
    }


def render_page(
    template_name,
    active_page,
    page_title,
    page_subtitle,
    start_page=1,
    pages=1,
    per_page=15,
    media_pages=None,
):
    return render_template(
        template_name,
        active_page=active_page,
        page_title=page_title,
        page_subtitle=page_subtitle,
        **build_page_context(start_page=start_page, pages=pages, per_page=per_page, media_pages=media_pages),
    )
