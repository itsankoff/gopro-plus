from typing import Any

from flask import Blueprint, jsonify, request

from gopro_plus.web.context import get_root_paths, list_folders_at_path, render_page

system_bp = Blueprint("system", __name__)


@system_bp.get("/system")
def system_page():
    return render_page(
        "system.html",
        active_page="system",
        page_title="System and activity",
        page_subtitle="Folder browser, Docker status, and recent activity.",
    )


@system_bp.get("/api/list-folders")
def api_list_folders():
    path = request.args.get("path", "").strip()

    if not path:
        root_paths = get_root_paths()
        return jsonify(
            {
                "current_path": "root",
                "parent_path": None,
                "roots": root_paths,
                "folders": [],
                "is_root": True,
            }
        )

    result: dict[str, Any] = list_folders_at_path(path)
    result.setdefault("roots", get_root_paths())
    return jsonify(result)
