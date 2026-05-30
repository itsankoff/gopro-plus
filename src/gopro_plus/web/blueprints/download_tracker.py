from flask import Blueprint, flash, redirect, request, url_for

from gopro_plus.web.context import render_page
from gopro_plus.web.state import add_activity
from gopro_plus.web.tracker import (
    process_all_incomplete_jobs,
    process_tracker_job_chunks,
    process_tracker_job_specific_chunks,
    verify_download_coverage,
)

download_tracker_bp = Blueprint("download_tracker", __name__)


@download_tracker_bp.get("/downloads/tracker")
def download_tracker_page():
    return render_page(
        "download_tracker.html",
        active_page="downloads",
        page_title="Download management",
        page_subtitle="Review chunk status, recover missing parts, and verify cloud coverage.",
    )


@download_tracker_bp.post("/verify-download-coverage")
def verify_download_coverage_page():
    result = verify_download_coverage()
    if result.get("error"):
        flash(result["error"], "error")
        add_activity(result["error"], "error")
        return redirect(url_for("download_tracker.download_tracker_page"))

    warning = str(result.get("warning") or "").strip()
    if warning:
        flash(warning, "info")
        add_activity(warning, "info")

    status = str(result.get("status") or "").strip()
    missing_count = int(result.get("missing_count", 0))
    total_available = int(result.get("total_available", 0))
    extra_downloaded_count = int(result.get("extra_downloaded_count", 0))

    if status == "unknown":
        message = "Verification finished, but GoPro returned zero cloud items."
        if extra_downloaded_count:
            message += f" {extra_downloaded_count} local manifest item(s) are not present in the cloud listing."
        flash(message, "info")
        add_activity(message, "info")
        return redirect(url_for("download_tracker.download_tracker_page"))

    if missing_count:
        message = (
            f"Verification finished: {missing_count} of {total_available} GoPro item(s) are not marked downloaded locally."
        )
        if extra_downloaded_count:
            message += f" {extra_downloaded_count} local manifest item(s) are no longer present in GoPro cloud."
        flash(message, "error")
        add_activity(message, "error")
    else:
        message = f"Verification finished: all {total_available} GoPro item(s) are accounted for locally."
        if extra_downloaded_count:
            message += f" {extra_downloaded_count} local manifest item(s) are no longer present in GoPro cloud."
        flash(message, "success")
        add_activity(message, "success")

    return redirect(url_for("download_tracker.download_tracker_page"))


@download_tracker_bp.post("/retry-download-tracker-job")
def retry_download_tracker_job():
    job_id = request.form.get("job_id", "").strip()
    if not job_id:
        flash("Missing tracker job id.", "error")
        return redirect(url_for("download_tracker.download_tracker_page"))

    result = process_tracker_job_chunks(job_id, retry_failed_only=True)
    if result.get("error"):
        flash(result["error"], "error")
        add_activity(result["error"], "error")
        return redirect(url_for("download_tracker.download_tracker_page"))

    completed = int(result.get("completed", 0))
    failed = int(result.get("failed", 0))
    skipped = int(result.get("skipped", 0))
    message = f"Retry complete for job {job_id}: {completed} chunk(s) recovered."
    if skipped:
        message += f" {skipped} already complete."
    if failed:
        message += f" {failed} still failing."
        flash(message, "error")
        add_activity(message, "error")
    else:
        flash(message, "success")
        add_activity(message, "success")
    return redirect(url_for("download_tracker.download_tracker_page"))


@download_tracker_bp.post("/download-selected-chunks")
def download_selected_chunks():
    job_id = request.form.get("job_id", "").strip()
    chunk_numbers_raw = request.form.getlist("chunk_numbers")

    if not job_id:
        flash("Missing tracker job id.", "error")
        return redirect(url_for("download_tracker.download_tracker_page"))

    try:
        chunk_numbers = [int(n) for n in chunk_numbers_raw if str(n).strip()]
    except ValueError:
        flash("Invalid chunk selection.", "error")
        return redirect(url_for("download_tracker.download_tracker_page"))

    if not chunk_numbers:
        flash("No chunks selected. Tick at least one pending chunk.", "info")
        return redirect(url_for("download_tracker.download_tracker_page"))

    result = process_tracker_job_specific_chunks(job_id, chunk_numbers)
    if result.get("error"):
        flash(result["error"], "error")
        add_activity(result["error"], "error")
        return redirect(url_for("download_tracker.download_tracker_page"))

    completed = int(result.get("completed", 0))
    failed = int(result.get("failed", 0))
    skipped = int(result.get("skipped", 0))
    message = f"Downloaded {completed} selected chunk(s)."
    if skipped:
        message += f" {skipped} already complete (skipped)."
    if failed:
        message += f" {failed} chunk(s) failed."
        flash(message, "error")
        add_activity(message, "error")
    else:
        flash(message, "success")
        add_activity(message, "success")
    return redirect(url_for("download_tracker.download_tracker_page"))


@download_tracker_bp.post("/download-all-incomplete")
def download_all_incomplete():
    result = process_all_incomplete_jobs()
    if result.get("error"):
        flash(result["error"], "error")
        add_activity(result["error"], "error")
        return redirect(url_for("download_tracker.download_tracker_page"))

    jobs_processed = int(result.get("jobs_processed", 0))
    completed = int(result.get("completed", 0))
    failed = int(result.get("failed", 0))
    skipped = int(result.get("skipped", 0))

    if jobs_processed == 0:
        flash("No incomplete jobs found — everything is already complete.", "info")
        return redirect(url_for("download_tracker.download_tracker_page"))

    message = f"Processed {jobs_processed} job(s): {completed} chunk(s) downloaded."
    if skipped:
        message += f" {skipped} already complete (skipped)."
    if failed:
        message += f" {failed} chunk(s) failed."
        flash(message, "error")
        add_activity(message, "error")
    else:
        flash(message, "success")
        add_activity(message, "success")
    return redirect(url_for("download_tracker.download_tracker_page"))
