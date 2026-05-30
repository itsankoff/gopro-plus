import io
import re
import zipfile

from flask import Blueprint, flash, redirect, request, send_file, send_from_directory, url_for

from gopro_plus.web.context import group_downloads_by_date, render_page
from gopro_plus.web.state import add_activity, get_download_dir

download_files_bp = Blueprint("download_files", __name__)


@download_files_bp.get("/downloads/files")
def download_files_page():
    return render_page(
        "download_files.html",
        active_page="downloads",
        page_title="Download management",
        page_subtitle="Manage saved zip files and date bundles.",
    )


@download_files_bp.get("/files/<path:filename>")
def download_file(filename):
    download_dir = get_download_dir()
    return send_from_directory(download_dir, filename, as_attachment=False)


@download_files_bp.post("/files/<path:filename>/delete")
def delete_file(filename):
    download_dir = get_download_dir()
    target = (download_dir / filename).resolve()
    root = download_dir.resolve()
    if root not in target.parents and target != root:
        flash("Invalid file path.", "error")
        return redirect(url_for("download_files.download_files_page"))

    if not target.exists() or not target.is_file():
        flash("File not found.", "error")
        return redirect(url_for("download_files.download_files_page"))

    target.unlink()
    message = f"Deleted {filename}."
    flash(message, "success")
    add_activity(message, "success")
    return redirect(url_for("download_files.download_files_page"))


@download_files_bp.post("/files/bulk-delete")
def bulk_delete_files():
    filenames = request.form.getlist("files")
    if not filenames:
        flash("Select at least one file to delete.", "error")
        return redirect(url_for("download_files.download_files_page"))

    deleted = 0
    skipped = 0
    for filename in filenames:
        target = (get_download_dir() / filename).resolve()
        root = get_download_dir().resolve()
        if root not in target.parents and target != root:
            skipped += 1
            continue
        if target.exists() and target.is_file():
            target.unlink()
            deleted += 1

    message = f"Deleted {deleted} file(s)."
    if skipped:
        message += f" Skipped {skipped} invalid selection(s)."
    flash(message, "success" if deleted else "info")
    add_activity(message, "success" if deleted else "info")
    return redirect(url_for("download_files.download_files_page"))


@download_files_bp.get("/download-by-date")
def download_by_date():
    date = request.args.get("date", "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        flash("Invalid date.", "error")
        return redirect(url_for("download_files.download_files_page"))

    groups = group_downloads_by_date()
    group = next((g for g in groups if g["date"] == date), None)
    if not group or not group["files"]:
        flash(f"No files found for {date}.", "info")
        return redirect(url_for("download_files.download_files_page"))

    download_dir = get_download_dir().resolve()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        for file_info in group["files"]:
            target = (download_dir / file_info["name"]).resolve()
            if download_dir not in target.parents and target != download_dir:
                continue
            if target.exists() and target.is_file():
                zf.write(target, file_info["name"])
    buf.seek(0)
    add_activity(f"Bundled {group['count']} file(s) for {date}.", "success")
    return send_file(
        buf,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"gopro_{date}.zip",
    )


@download_files_bp.post("/download-by-dates")
def download_by_dates():
    dates = request.form.getlist("dates")
    if not dates:
        flash("Select at least one date to download.", "error")
        return redirect(url_for("download_files.download_files_page"))

    for date in dates:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date.strip()):
            flash("Invalid date format.", "error")
            return redirect(url_for("download_files.download_files_page"))

    groups = group_downloads_by_date()
    selected_groups = [g for g in groups if g["date"] in dates]
    if not selected_groups:
        flash("No files found for selected dates.", "info")
        return redirect(url_for("download_files.download_files_page"))

    total_files = sum(g["count"] for g in selected_groups)
    download_dir = get_download_dir().resolve()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        for group in selected_groups:
            for file_info in group["files"]:
                target = (download_dir / file_info["name"]).resolve()
                if download_dir not in target.parents and target != download_dir:
                    continue
                if target.exists() and target.is_file():
                    zf.write(target, file_info["name"])

    buf.seek(0)
    date_range = (
        f"{selected_groups[0]['date']}"
        if len(selected_groups) == 1
        else f"{selected_groups[-1]['date']}_to_{selected_groups[0]['date']}"
    )
    add_activity(f"Bundled {total_files} file(s) from {len(selected_groups)} date(s).", "success")
    return send_file(
        buf,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"gopro_{date_range}.zip",
    )
