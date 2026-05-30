import json
import os
import platform
from datetime import datetime
from pathlib import Path

from gopro_plus.client import GoProPlus


DOWNLOAD_DIR = Path("./download")
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
SETTINGS_FILE = DOWNLOAD_DIR / ".ui-settings.json"
MAX_ACTIVITY_ITEMS = 12
MAX_TRACKER_ITEMS = 20

_DOCKER_MOUNT = Path("/app/download")
_DEFAULT_DOWNLOAD_PATH = str(_DOCKER_MOUNT) if _DOCKER_MOUNT.exists() else str(DOWNLOAD_DIR)

state: dict = {
    "auth_token": os.environ.get("GOPRO_AUTH_TOKEN"),
    "user_id": os.environ.get("GOPRO_USER_ID"),
    "download_path": _DEFAULT_DOWNLOAD_PATH,
    "approved_locations": [],
    "activity": [],
}


def get_client():
    auth_token = str(state.get("auth_token") or "").strip()
    user_id = str(state.get("user_id") or "").strip()
    if not auth_token or not user_id:
        return None
    return GoProPlus(auth_token, user_id)


def get_download_dir() -> Path:
    path_value = state.get("download_path", str(DOWNLOAD_DIR))
    resolved, _ = normalize_download_path(path_value)
    if resolved is None:
        return DOWNLOAD_DIR
    return resolved


def get_manifest_path() -> Path:
    return get_download_dir() / ".download_manifest.json"


def load_manifest() -> dict:
    client = get_client()
    if not client:
        return {"downloaded_ids": [], "files": {}}
    return client.load_download_manifest(str(get_manifest_path()))


def save_manifest(manifest: dict) -> None:
    client = get_client()
    if client:
        client.save_download_manifest(str(get_manifest_path()), manifest)


def is_downloaded(media_id: str) -> bool:
    client = get_client()
    if not client:
        return False
    return client.is_downloaded(media_id, str(get_manifest_path()))


def mark_downloaded(ids: list) -> None:
    client = get_client()
    if client:
        client.mark_downloaded(ids, str(get_manifest_path()))


def normalize_download_path(raw_path: str):
    if not raw_path:
        return None, "Please choose a download folder."

    candidate = Path(raw_path).expanduser()
    try:
        candidate.mkdir(parents=True, exist_ok=True)
        resolved = candidate.resolve()
    except (OSError, PermissionError, RuntimeError) as exc:
        return None, f"Unable to access that folder: {exc}"

    if not resolved.exists() or not resolved.is_dir():
        return None, "The selected path is not a folder."

    if not os.access(resolved, os.R_OK | os.W_OK):
        return None, "The selected folder is not readable and writable."

    return resolved, None


def load_settings() -> dict:
    if not SETTINGS_FILE.exists():
        return {"approved_locations": []}

    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as fh:
            settings = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {"approved_locations": []}

    if not isinstance(settings, dict):
        return {"approved_locations": []}

    settings.setdefault("approved_locations", [])
    return settings


def save_settings(settings: dict) -> None:
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(SETTINGS_FILE, "w", encoding="utf-8") as fh:
        json.dump(settings, fh, indent=2)


def build_location_label(path_value: str) -> str:
    path = Path(path_value)
    normalized = str(path).replace("\\", "/").lower()

    if platform.system() == "Windows":
        return str(path)

    if normalized.startswith("/run/desktop/mnt/host/"):
        suffix = path.parts[-1].upper() if path.parts else path.name.upper()
        return f"{suffix}:\\"

    if normalized.startswith("/mnt/") and len(path.parts) >= 3 and len(path.parts[2]) == 1:
        return f"{path.parts[2].upper()}:\\"

    if normalized.startswith("/var/lib/docker/volumes"):
        return "Docker volumes"

    if normalized.startswith("/mnt/wsl"):
        return "WSL mounts"

    return path.name or str(path)


def ensure_approved_location(path) -> None:
    resolved = str(Path(path).resolve())
    settings = load_settings()
    approved_locations = settings.get("approved_locations", [])
    if not any(item.get("path") == resolved for item in approved_locations):
        approved_locations.insert(0, {"label": build_location_label(resolved), "path": resolved})
        settings["approved_locations"] = approved_locations[:10]
        save_settings(settings)

    state["approved_locations"] = settings.get("approved_locations", [])


def add_activity(message: str, level: str = "info") -> None:
    activity = state.setdefault("activity", [])
    activity.insert(
        0,
        {
            "time": datetime.now().strftime("%H:%M"),
            "message": message,
            "level": level,
        },
    )
    del activity[MAX_ACTIVITY_ITEMS:]
