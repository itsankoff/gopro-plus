from flask import Blueprint, flash, redirect, request, url_for

from gopro_plus.web.context import render_page
from gopro_plus.web.state import (
    add_activity,
    ensure_approved_location,
    get_client,
    normalize_download_path,
    state,
)

setup_bp = Blueprint("setup", __name__)


@setup_bp.get("/setup")
def setup_page():
    return render_page(
        "setup.html",
        active_page="setup",
        page_title="Connect your GoPro account",
        page_subtitle="Save credentials and choose the download folder.",
    )


@setup_bp.post("/credentials")
def save_credentials():
    state["auth_token"] = request.form.get("auth_token", "").strip()
    state["user_id"] = request.form.get("user_id", "").strip()

    download_path = request.form.get("download_path", "").strip()
    if download_path:
        resolved_path, path_error = normalize_download_path(download_path)
        if path_error:
            flash(path_error, "error")
            add_activity(path_error, "error")
            return redirect(url_for("setup.setup_page"))

        state["download_path"] = str(resolved_path)
        ensure_approved_location(resolved_path)

    client = get_client()
    if not client or not client.validate():
        message = "Credentials were saved but validation failed. Check AUTH_TOKEN and USER_ID."
        flash(message, "error")
        add_activity(message, "error")
    else:
        message = "Credentials saved and validated."
        flash(message, "success")
        add_activity(message, "success")

    return redirect(url_for("setup.setup_page"))
