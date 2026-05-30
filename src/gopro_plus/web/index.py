import json

from gopro_plus.web.state import get_download_dir, load_manifest, state


def get_index_file_path():
    return get_download_dir() / ".media_index.json"


def load_saved_index():
    try:
        path = get_index_file_path()
        if path.exists():
            with open(path, "r", encoding="utf-8") as fh:
                return json.load(fh)
    except (OSError, json.JSONDecodeError):
        pass
    return None


def save_index_to_disk(index: dict) -> None:
    try:
        path = get_index_file_path()
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(index, fh, indent=2)
    except OSError:
        pass


def get_index_summary():
    index = state.get("media_index")
    if index is None:
        index = load_saved_index()
        if index:
            state["media_index"] = index
    if not index:
        return None

    manifest = load_manifest()
    downloaded_set = set(manifest.get("downloaded_ids", []))
    dates = index.get("dates", {})

    groups = []
    for date, ids in dates.items():
        downloaded = sum(1 for item_id in ids if item_id in downloaded_set)
        groups.append(
            {
                "date": date,
                "count": len(ids),
                "downloaded": downloaded,
                "remaining": len(ids) - downloaded,
            }
        )

    return {
        "groups": sorted(groups, key=lambda g: g["date"], reverse=True),
        "total_items": index.get("total_items", 0),
        "total_dates": len(dates),
        "built_at": index.get("built_at", ""),
        "has_size_metadata": bool(index.get("id_sizes")),
    }
