import re
from datetime import datetime

from flask import Blueprint, flash, redirect, request, url_for

from gopro_plus.web.context import render_page
from gopro_plus.web.index import load_saved_index, save_index_to_disk
from gopro_plus.web.state import add_activity, get_client, load_manifest, state
from gopro_plus.web.tracker import build_file_chunks, create_tracker_job, process_tracker_job_chunks

download_index_bp = Blueprint("download_index", __name__)


@download_index_bp.get("/downloads/index")
def download_index_page():
    return render_page(
        "download_index.html",
        active_page="downloads",
        page_title="Download management",
        page_subtitle="Build index and download clips by date.",
    )


@download_index_bp.post("/build-index")
def build_index():
    client = get_client()
    if not client:
        flash("Please save credentials first.", "error")
        return redirect(url_for("setup.setup_page"))

    add_activity("Building media index — scanning all API pages…", "info")
    raw = client.scan_media_for_index()
    if not raw.get("dates"):
        message = "Index build failed. Check your credentials and try again."
        flash(message, "error")
        add_activity(message, "error")
        return redirect(url_for("download_index.download_index_page"))

    raw["built_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    state["media_index"] = raw
    save_index_to_disk(raw)
    total_items = raw["total_items"]
    num_dates = len(raw["dates"])
    total_pages = raw["total_pages"]
    message = f"Index built: {total_items} clip(s) across {num_dates} date(s) — {total_pages} API page(s) scanned."
    flash(message, "success")
    add_activity(message, "success")
    return redirect(url_for("download_index.download_index_page"))


@download_index_bp.post("/download-date-from-index")
def download_date_from_index():
    date = request.form.get("date", "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        flash("Invalid date.", "error")
        return redirect(url_for("download_index.download_index_page"))

    index = state.get("media_index") or load_saved_index()
    if not index:
        flash("No media index found. Build the index first.", "error")
        return redirect(url_for("download_index.download_index_page"))

    all_ids = index.get("dates", {}).get(date, [])
    if not all_ids:
        flash(f"No clips found for {date} in the index.", "info")
        return redirect(url_for("download_index.download_index_page"))

    client = get_client()
    if not client:
        flash("Please save credentials first.", "error")
        return redirect(url_for("setup.setup_page"))

    manifest = load_manifest()
    downloaded_set = set(manifest.get("downloaded_ids", []))
    ids_to_download = [item_id for item_id in all_ids if item_id not in downloaded_set]
    if not ids_to_download:
        flash(f"All {len(all_ids)} clip(s) for {date} are already downloaded.", "info")
        return redirect(url_for("download_index.download_index_page"))

    id_sizes = index.get("id_sizes", {}) if isinstance(index, dict) else {}
    batches = build_file_chunks(ids_to_download, id_sizes=id_sizes)
    if not id_sizes:
        flash(
            "Index does not include file sizes yet. Rebuild index to enable 200MB chunk packing; using safe fallback chunks now.",
            "info",
        )

    tracker_job = create_tracker_job(date, batches)
    result = process_tracker_job_chunks(tracker_job.get("job_id"), retry_failed_only=False)
    if result.get("error"):
        flash(result["error"], "error")
        add_activity(result["error"], "error")
        return redirect(url_for("download_tracker.download_tracker_page"))

    updated_job = result.get("job", tracker_job)
    downloaded_count = sum(
        chunk.get("item_count", 0)
        for chunk in updated_job.get("chunks", [])
        if chunk.get("status") == "done"
    )
    failed_chunks = int(result.get("failed", 0))
    msg = f"Downloaded {downloaded_count} clip(s) for {date} ({len(batches)} chunk file(s))."
    if failed_chunks:
        msg += f" {failed_chunks} chunk(s) failed. Use Download Tracker to retry failed chunks."
        flash(msg, "error")
        add_activity(msg, "error")
        return redirect(url_for("download_tracker.download_tracker_page"))

    flash(msg, "success")
    add_activity(msg, "success")
    return redirect(url_for("download_tracker.download_tracker_page"))


@download_index_bp.post("/download-dates-from-index")
def download_dates_from_index():
    dates = [d.strip() for d in request.form.getlist("dates")]
    if not dates:
        flash("Select at least one date.", "error")
        return redirect(url_for("download_index.download_index_page"))

    for date in dates:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            flash("Invalid date format in selection.", "error")
            return redirect(url_for("download_index.download_index_page"))

    index = state.get("media_index") or load_saved_index()
    if not index:
        flash("No media index found. Build the index first.", "error")
        return redirect(url_for("download_index.download_index_page"))

    client = get_client()
    if not client:
        flash("Please save credentials first.", "error")
        return redirect(url_for("setup.setup_page"))

    manifest = load_manifest()
    downloaded_set = set(manifest.get("downloaded_ids", []))
    id_sizes = index.get("id_sizes", {}) if isinstance(index, dict) else {}
    if not id_sizes:
        flash(
            "Index does not include file sizes yet. Rebuild index to enable 200MB chunk packing; using safe fallback chunks now.",
            "info",
        )

    total_downloaded = 0
    total_skipped = 0
    total_failed_chunks = 0

    for date in sorted(dates):
        all_ids = index.get("dates", {}).get(date, [])
        ids_to_download = [item_id for item_id in all_ids if item_id not in downloaded_set]
        total_skipped += len(all_ids) - len(ids_to_download)
        if not ids_to_download:
            continue

        batches = build_file_chunks(ids_to_download, id_sizes=id_sizes)
        tracker_job = create_tracker_job(date, batches)
        result = process_tracker_job_chunks(tracker_job.get("job_id"), retry_failed_only=False)
        if result.get("error"):
            flash(result["error"], "error")
            add_activity(result["error"], "error")
            return redirect(url_for("download_tracker.download_tracker_page"))

        updated_job = result.get("job", tracker_job)
        for chunk in updated_job.get("chunks", []):
            if chunk.get("status") == "done":
                ids_done = chunk.get("ids", [])
                total_downloaded += len(ids_done)
                downloaded_set.update(ids_done)
        total_failed_chunks += int(result.get("failed", 0))

    msg = f"Downloaded {total_downloaded} clip(s) across {len(dates)} date(s)."
    if total_skipped:
        msg += f" {total_skipped} already downloaded (skipped)."
    if total_failed_chunks:
        msg += f" {total_failed_chunks} chunk(s) failed. Use Download Tracker to retry failed chunks."
        flash(msg, "error")
        add_activity(msg, "error")
        return redirect(url_for("download_tracker.download_tracker_page"))

    flash(msg, "success")
    add_activity(msg, "success")
    return redirect(url_for("download_tracker.download_tracker_page"))
