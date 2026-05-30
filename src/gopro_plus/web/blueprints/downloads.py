import errno
from typing import Any

from flask import Blueprint, flash, redirect, request, url_for

from gopro_plus.web.context import render_page
from gopro_plus.web.state import (
    add_activity,
    get_client,
    get_download_dir,
    is_downloaded,
    mark_downloaded,
)

downloads_bp = Blueprint("downloads", __name__)


def _render_downloads_page(start_page=1, pages=1, per_page=15, media_pages=None):
    return render_page(
        "download_management.html",
        active_page="downloads",
        page_title="Download management",
        page_subtitle="Load media pages and trigger downloads.",
        start_page=start_page,
        pages=pages,
        per_page=per_page,
        media_pages=media_pages,
    )


@downloads_bp.get("/downloads")
def download_management_page():
    return _render_downloads_page()


@downloads_bp.post("/media")
def fetch_media():
    client = get_client()
    if not client:
        flash("Please save credentials first.", "error")
        return redirect(url_for("setup.setup_page"))

    try:
        start_page = int(request.form.get("start_page", "1"))
        pages = int(request.form.get("pages", "1"))
        per_page = int(request.form.get("per_page", "15"))
    except ValueError:
        flash("Start page, pages, and per page must be integers.", "error")
        return redirect(url_for("downloads.download_management_page"))

    if start_page < 1 or pages < 1 or per_page < 1:
        flash("Start page, pages, and per page must all be >= 1.", "error")
        return redirect(url_for("downloads.download_management_page"))

    raw_media_pages = client.get_media(start_page=start_page, pages=pages, per_page=per_page)
    media_pages: dict[int, list[dict[str, Any]]] = raw_media_pages if isinstance(raw_media_pages, dict) else {}

    for _page, media in media_pages.items():
        for item in media:
            item["is_downloaded"] = is_downloaded(item["id"])

    if not media_pages:
        message = "Failed to fetch media pages. Verify credentials and try again."
        flash(message, "error")
        add_activity(message, "error")
    else:
        add_activity(f"Loaded {len(media_pages)} media page(s).", "success")

    return _render_downloads_page(start_page=start_page, pages=pages, per_page=per_page, media_pages=media_pages)


@downloads_bp.post("/download-page")
def download_page():
    client = get_client()
    if not client:
        flash("Please save credentials first.", "error")
        return redirect(url_for("setup.setup_page"))

    page = request.form.get("page", "1")
    ids_raw = request.form.get("ids", "")
    ids = [item.strip() for item in ids_raw.split(",") if item.strip()]

    if not ids:
        flash("No media IDs found for this page.", "error")
        return redirect(url_for("downloads.download_management_page"))

    download_dir = get_download_dir()
    ids_to_download = [item_id for item_id in ids if not is_downloaded(item_id)]

    if not ids_to_download:
        flash(f"All media on page {page} has already been downloaded.", "info")
        add_activity(f"Skipped page {page}; everything was already downloaded.", "info")
        return redirect(url_for("downloads.download_management_page"))

    out_path = download_dir / f"{page}_page.zip"
    try:
        ok = client.download_media_ids(ids_to_download, str(out_path), progress_mode="noline")
    except OSError as exc:
        if exc.errno == errno.ENOSPC:
            message = f"Download failed: no space left on device. Check that '{download_dir}' has free space."
        else:
            message = f"Download failed: {exc}"
        flash(message, "error")
        add_activity(message, "error")
        return redirect(url_for("downloads.download_management_page"))

    if not ok:
        message = "Download failed for selected page."
        flash(message, "error")
        add_activity(message, "error")
    else:
        mark_downloaded(ids_to_download)
        message = f"Downloaded page {page} to {out_path.name}. ({len(ids_to_download)} files)"
        flash(message, "success")
        add_activity(message, "success")

    return redirect(url_for("downloads.download_management_page"))


@downloads_bp.post("/download-all")
def download_all():
    client = get_client()
    if not client:
        flash("Please save credentials first.", "error")
        return redirect(url_for("setup.setup_page"))

    per_page = 30
    total_pages = client.get_total_pages(per_page=per_page)

    if total_pages == 0:
        message = "Could not determine total pages. Check your credentials."
        flash(message, "error")
        add_activity(message, "error")
        return redirect(url_for("downloads.download_management_page"))

    download_dir = get_download_dir()
    downloaded_count = 0
    skipped_count = 0

    for page_num in range(1, total_pages + 1):
        raw_media_pages = client.get_media(start_page=page_num, pages=1, per_page=per_page)
        if not isinstance(raw_media_pages, dict) or not raw_media_pages:
            continue

        media = raw_media_pages.get(page_num, [])
        if not isinstance(media, list):
            media = []
        ids = [item["id"] for item in media if isinstance(item, dict) and "id" in item]
        ids_to_download = [item_id for item_id in ids if not is_downloaded(item_id)]
        skipped_count += len(ids) - len(ids_to_download)

        if ids_to_download:
            out_path = download_dir / f"all_page_{page_num}.zip"
            try:
                ok = client.download_media_ids(ids_to_download, str(out_path), progress_mode="noline")
            except OSError as exc:
                if exc.errno == errno.ENOSPC:
                    msg = f"Download stopped on page {page_num}: no space left on device. Check that '{download_dir}' has free space."
                else:
                    msg = f"Download stopped on page {page_num}: {exc}"
                flash(msg, "error")
                add_activity(msg, "error")
                break
            if ok:
                mark_downloaded(ids_to_download)
                downloaded_count += len(ids_to_download)

    total_msg = f"Downloaded all media: {downloaded_count} new files"
    if skipped_count > 0:
        total_msg += f", {skipped_count} already downloaded"
    total_msg += "."
    flash(total_msg, "success")
    add_activity(total_msg, "success")
    return redirect(url_for("downloads.download_management_page"))
