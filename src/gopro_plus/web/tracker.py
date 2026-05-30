import errno
import json
import secrets
from datetime import datetime
from typing import Any

from gopro_plus.web.state import (
    MAX_TRACKER_ITEMS,
    get_client,
    get_download_dir,
    load_manifest,
    mark_downloaded,
)

DOWNLOAD_BATCH_SIZE = 30
MIN_CHUNK_SIZE_MB = 200
MIN_CHUNK_SIZE_BYTES = MIN_CHUNK_SIZE_MB * 1024 * 1024


def build_file_chunks(ids, id_sizes=None, min_chunk_size_bytes=MIN_CHUNK_SIZE_BYTES):
    """Build download chunks by combining small files up to a minimum size target."""
    id_sizes = id_sizes or {}
    chunks = []
    current_chunk: list = []
    current_size = 0

    for item_id in ids:
        raw_size = id_sizes.get(item_id, 0)
        try:
            item_size = int(raw_size)
        except (TypeError, ValueError):
            item_size = 0

        if item_size <= 0:
            if current_chunk:
                chunks.append(current_chunk)
                current_chunk = []
                current_size = 0
            chunks.append([item_id])
            continue

        if item_size >= min_chunk_size_bytes:
            if current_chunk:
                chunks.append(current_chunk)
                current_chunk = []
                current_size = 0
            chunks.append([item_id])
            continue

        current_chunk.append(item_id)
        current_size += item_size

        if current_size >= min_chunk_size_bytes:
            chunks.append(current_chunk)
            current_chunk = []
            current_size = 0

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def get_tracker_file_path():
    return get_download_dir() / ".download_tracker.json"


def get_verification_file_path():
    return get_download_dir() / ".download_verification.json"


def load_download_tracker() -> dict:
    default_tracker: dict = {"jobs": []}
    path = get_tracker_file_path()
    if not path.exists():
        return default_tracker

    try:
        with open(path, "r", encoding="utf-8") as fh:
            tracker = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return default_tracker

    if not isinstance(tracker, dict):
        return default_tracker

    jobs = tracker.get("jobs", [])
    if not isinstance(jobs, list):
        return default_tracker

    return {"jobs": jobs}


def save_download_tracker(tracker: dict) -> None:
    path = get_tracker_file_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(tracker, fh, indent=2)


def load_download_verification() -> dict:
    default_summary = {
        "checked_at": "",
        "status": "unknown",
        "total_available": 0,
        "matched_count": 0,
        "missing_count": 0,
        "missing_dates": [],
        "extra_downloaded_count": 0,
        "extra_downloaded_ids": [],
    }
    path = get_verification_file_path()
    if not path.exists():
        return default_summary

    try:
        with open(path, "r", encoding="utf-8") as fh:
            summary = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return default_summary

    if not isinstance(summary, dict):
        return default_summary

    default_summary.update(summary)
    if not isinstance(default_summary.get("missing_dates"), list):
        default_summary["missing_dates"] = []
    if not isinstance(default_summary.get("extra_downloaded_ids"), list):
        default_summary["extra_downloaded_ids"] = []
    return default_summary


def save_download_verification(summary: dict) -> None:
    path = get_verification_file_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)


def verify_download_coverage(max_missing_dates: int = 8, max_extra_ids: int = 10) -> dict[str, Any]:
    """Compare GoPro cloud media ids against the local manifest and persist the latest summary."""
    client = get_client()
    if not client:
        return {"error": "Please save credentials first."}

    scan_result = client.scan_media_for_index(per_page=100)
    if not scan_result.get("success", True):
        return {
            "error": scan_result.get(
                "error",
                "Could not fetch the media listing from GoPro cloud.",
            )
        }

    all_dates = scan_result.get("dates", {})
    available_ids = {
        item_id
        for media_ids in all_dates.values()
        for item_id in media_ids
        if item_id
    }

    manifest = load_manifest()
    downloaded_ids = {
        str(item_id)
        for item_id in manifest.get("downloaded_ids", [])
        if str(item_id).strip()
    }

    missing_ids = available_ids - downloaded_ids
    extra_downloaded_ids = sorted(downloaded_ids - available_ids)
    missing_dates = []
    for date_str, media_ids in sorted(all_dates.items()):
        date_missing = sum(1 for item_id in media_ids if item_id in missing_ids)
        if date_missing:
            missing_dates.append(
                {
                    "date": date_str,
                    "missing_count": date_missing,
                    "total_count": len(media_ids),
                }
            )

    missing_dates.sort(key=lambda item: (-item["missing_count"], item["date"]))
    checked_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    summary_status = "complete" if not missing_ids else "incomplete"
    warning = ""
    if not available_ids and downloaded_ids:
        summary_status = "unknown"
        warning = (
            "GoPro cloud returned zero media items while your local manifest has entries. "
            "This can happen with expired credentials, insufficient access, or a temporary API issue."
        )

    summary = {
        "checked_at": checked_at,
        "status": summary_status,
        "total_available": len(available_ids),
        "matched_count": len(available_ids & downloaded_ids),
        "missing_count": len(missing_ids),
        "missing_dates": missing_dates[:max_missing_dates],
        "extra_downloaded_count": len(extra_downloaded_ids),
        "extra_downloaded_ids": extra_downloaded_ids[:max_extra_ids],
        "total_pages_scanned": int(scan_result.get("total_pages", 0) or 0),
    }
    if warning:
        summary["warning"] = warning
    save_download_verification(summary)
    return summary


def _refresh_tracker_job(job: dict) -> dict:
    chunks = job.get("chunks", [])
    total_chunks = len(chunks)
    completed_chunks = sum(1 for chunk in chunks if chunk.get("status") == "done")
    failed_chunks = sum(1 for chunk in chunks if chunk.get("status") == "failed")
    pending_chunks = sum(1 for chunk in chunks if chunk.get("status") == "pending")

    job["total_chunks"] = total_chunks
    job["completed_chunks"] = completed_chunks
    job["failed_chunks"] = failed_chunks
    job["pending_chunks"] = pending_chunks

    if total_chunks == 0:
        job["status"] = "pending"
    elif completed_chunks == total_chunks:
        job["status"] = "complete"
    elif failed_chunks == total_chunks:
        job["status"] = "failed"
    elif failed_chunks > 0:
        job["status"] = "partial"
    elif completed_chunks > 0:
        job["status"] = "running"
    else:
        job["status"] = "pending"

    return job


def _find_tracker_job(tracker: dict, job_id: str):
    for job in tracker.get("jobs", []):
        if job.get("job_id") == job_id:
            return job
    return None


def create_tracker_job(date: str, batches: list) -> dict:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    job_id = f"{date}-{datetime.now().strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(3)}"

    chunks = []
    for idx, batch in enumerate(batches, 1):
        chunks.append(
            {
                "chunk_number": idx,
                "filename": f"{date}_part_{idx}.zip",
                "ids": batch,
                "item_count": len(batch),
                "attempts": 0,
                "status": "pending",
                "last_error": "",
            }
        )

    tracker = load_download_tracker()
    job = {
        "job_id": job_id,
        "date": date,
        "created_at": now,
        "updated_at": now,
        "chunk_size": max((len(batch) for batch in batches), default=0),
        "chunks": chunks,
    }
    _refresh_tracker_job(job)

    tracker_jobs = tracker.get("jobs", [])
    tracker_jobs.insert(0, job)
    tracker["jobs"] = tracker_jobs[:MAX_TRACKER_ITEMS]
    save_download_tracker(tracker)
    return job


def get_download_tracker_summary(limit: int = 8) -> list:
    tracker = load_download_tracker()
    jobs = []
    for raw_job in tracker.get("jobs", [])[:limit]:
        job = _refresh_tracker_job(raw_job)
        display_chunks = []
        for chunk in job.get("chunks", []):
            status = chunk.get("status", "pending")
            if status == "done":
                status_label = "Done"
            elif status == "failed":
                status_label = "Failed"
            elif status == "pending":
                status_label = "Pending"
            else:
                status_label = "Running"

            display_chunks.append(
                {
                    "chunk_number": chunk.get("chunk_number"),
                    "item_count": chunk.get("item_count", 0),
                    "attempts": chunk.get("attempts", 0),
                    "status": status,
                    "status_label": status_label,
                    "last_error": chunk.get("last_error", ""),
                }
            )

        jobs.append(
            {
                "job_id": job.get("job_id"),
                "date": job.get("date"),
                "created_at": job.get("created_at", ""),
                "updated_at": job.get("updated_at", ""),
                "status": job.get("status", "pending"),
                "total_chunks": job.get("total_chunks", 0),
                "completed_chunks": job.get("completed_chunks", 0),
                "failed_chunks": job.get("failed_chunks", 0),
                "pending_chunks": job.get("pending_chunks", 0),
                "chunks": display_chunks,
            }
        )
    return jobs


def process_tracker_job_chunks(job_id: str, retry_failed_only: bool = False) -> dict[str, Any]:
    client = get_client()
    if not client:
        return {"error": "Please save credentials first."}

    tracker = load_download_tracker()
    job = _find_tracker_job(tracker, job_id)
    if not job:
        return {"error": "Download tracker job was not found."}

    download_dir = get_download_dir()
    manifest = load_manifest()
    downloaded_set = set(manifest.get("downloaded_ids", []))

    completed_now = 0
    failed_now = 0
    skipped_now = 0

    for chunk in job.get("chunks", []):
        status = chunk.get("status")
        if retry_failed_only and status != "failed":
            continue

        chunk_ids = chunk.get("ids", [])
        ids_to_download = [item_id for item_id in chunk_ids if item_id not in downloaded_set]

        if not ids_to_download:
            chunk["status"] = "done"
            chunk["last_error"] = ""
            _refresh_tracker_job(job)
            job["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            save_download_tracker(tracker)
            skipped_now += 1
            continue

        chunk["attempts"] = int(chunk.get("attempts", 0)) + 1
        out_path = download_dir / chunk.get(
            "filename",
            f"{job.get('date', 'date')}_part_{chunk.get('chunk_number', 0)}.zip",
        )

        try:
            ok = client.download_media_ids(ids_to_download, str(out_path), progress_mode="noline")
        except OSError as exc:
            if exc.errno == errno.ENOSPC:
                chunk["status"] = "failed"
                chunk["last_error"] = "No space left on device."
                _refresh_tracker_job(job)
                job["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                save_download_tracker(tracker)
                return {
                    "error": f"No space left on device. Check that {str(download_dir)!r} has free space.",
                    "no_space": True,
                    "completed": completed_now,
                    "failed": failed_now + 1,
                    "skipped": skipped_now,
                }

            chunk["status"] = "failed"
            chunk["last_error"] = str(exc)
            failed_now += 1
            _refresh_tracker_job(job)
            job["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            save_download_tracker(tracker)
            continue

        if ok:
            chunk["status"] = "done"
            chunk["last_error"] = ""
            mark_downloaded(ids_to_download)
            downloaded_set.update(ids_to_download)
            completed_now += 1
        else:
            chunk["status"] = "failed"
            chunk["last_error"] = "Download failed for this chunk."
            failed_now += 1

        _refresh_tracker_job(job)
        job["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        save_download_tracker(tracker)

    _refresh_tracker_job(job)
    job["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_download_tracker(tracker)

    return {
        "completed": completed_now,
        "failed": failed_now,
        "skipped": skipped_now,
        "job": job,
    }


def process_tracker_job_specific_chunks(job_id: str, chunk_numbers: list) -> dict[str, Any]:
    """Download only the explicitly selected chunk numbers for a tracker job."""
    client = get_client()
    if not client:
        return {"error": "Please save credentials first."}

    tracker = load_download_tracker()
    job = _find_tracker_job(tracker, job_id)
    if not job:
        return {"error": "Download tracker job was not found."}

    if not chunk_numbers:
        return {"error": "No chunks selected."}

    chunk_numbers_set = {int(n) for n in chunk_numbers}
    download_dir = get_download_dir()
    manifest = load_manifest()
    downloaded_set = set(manifest.get("downloaded_ids", []))

    completed_now = 0
    failed_now = 0
    skipped_now = 0

    for chunk in job.get("chunks", []):
        if int(chunk.get("chunk_number", 0)) not in chunk_numbers_set:
            continue

        chunk_ids = chunk.get("ids", [])
        ids_to_download = [item_id for item_id in chunk_ids if item_id not in downloaded_set]

        if not ids_to_download:
            chunk["status"] = "done"
            chunk["last_error"] = ""
            _refresh_tracker_job(job)
            job["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            save_download_tracker(tracker)
            skipped_now += 1
            continue

        chunk["attempts"] = int(chunk.get("attempts", 0)) + 1
        out_path = download_dir / chunk.get(
            "filename",
            f"{job.get('date', 'date')}_part_{chunk.get('chunk_number', 0)}.zip",
        )

        try:
            ok = client.download_media_ids(ids_to_download, str(out_path), progress_mode="noline")
        except OSError as exc:
            if exc.errno == errno.ENOSPC:
                chunk["status"] = "failed"
                chunk["last_error"] = "No space left on device."
                _refresh_tracker_job(job)
                job["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                save_download_tracker(tracker)
                return {
                    "error": f"No space left on device. Check that {str(download_dir)!r} has free space.",
                    "no_space": True,
                    "completed": completed_now,
                    "failed": failed_now + 1,
                    "skipped": skipped_now,
                }
            chunk["status"] = "failed"
            chunk["last_error"] = str(exc)
            failed_now += 1
            _refresh_tracker_job(job)
            job["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            save_download_tracker(tracker)
            continue

        if ok:
            chunk["status"] = "done"
            chunk["last_error"] = ""
            mark_downloaded(ids_to_download)
            downloaded_set.update(ids_to_download)
            completed_now += 1
        else:
            chunk["status"] = "failed"
            chunk["last_error"] = "Download failed for this chunk."
            failed_now += 1

        _refresh_tracker_job(job)
        job["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        save_download_tracker(tracker)

    _refresh_tracker_job(job)
    job["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_download_tracker(tracker)

    return {
        "completed": completed_now,
        "failed": failed_now,
        "skipped": skipped_now,
        "job": job,
    }


def process_all_incomplete_jobs() -> dict[str, Any]:
    """Process all pending and failed chunks across every incomplete tracker job."""
    client = get_client()
    if not client:
        return {"error": "Please save credentials first."}

    tracker = load_download_tracker()
    total_completed = 0
    total_failed = 0
    total_skipped = 0
    jobs_processed = 0

    for raw_job in tracker.get("jobs", []):
        _refresh_tracker_job(raw_job)
        has_work = any(
            chunk.get("status") in ("pending", "failed")
            for chunk in raw_job.get("chunks", [])
        )
        if not has_work:
            continue

        job_id = raw_job.get("job_id")
        result = process_tracker_job_chunks(job_id, retry_failed_only=False)
        if result.get("no_space"):
            return result

        total_completed += int(result.get("completed", 0))
        total_failed += int(result.get("failed", 0))
        total_skipped += int(result.get("skipped", 0))
        jobs_processed += 1

    return {
        "completed": total_completed,
        "failed": total_failed,
        "skipped": total_skipped,
        "jobs_processed": jobs_processed,
    }
