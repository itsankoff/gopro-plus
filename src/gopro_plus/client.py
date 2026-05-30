import json
import os
import sys
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


DEFAULT_TIMEOUT = (5, 60)
DOWNLOAD_STREAM_MAX_ATTEMPTS = 3


class GoProPlus:
    def __init__(self, auth_token, user_id):
        self.base = "api.gopro.com"
        self.host = f"https://{self.base}"
        self.auth_token = auth_token
        self.user_id = user_id
        self.session = requests.Session()
        retry = Retry(
            total=3,
            connect=3,
            read=3,
            status=3,
            backoff_factor=0.5,
            allowed_methods=frozenset(["GET"]),
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

    def default_headers(self):
        return {
            "Accept": "application/vnd.gopro.jk.media+json; version=2.0.0",
            "Accept-Language": "en-US,en;q=0.9,bg;q=0.8,es;q=0.7",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        }

    def default_cookies(self):
        return {
            "gp_access_token": self.auth_token,
            "gp_user_id": self.user_id,
        }

    def validate(self):
        url = f"{self.host}/media/user"
        try:
            resp = self.session.get(
                url,
                headers=self.default_headers(),
                cookies=self.default_cookies(),
                timeout=DEFAULT_TIMEOUT,
            )
        except requests.RequestException:
            return False

        return resp.status_code == 200

    def parse_error(self, resp):
        try:
            err = resp.json()
        except ValueError:
            err = resp.text
        return err

    def get_ids_from_media(self, media):
        return [x["id"] for x in media]

    def get_filenames_from_media(self, media):
        return [x["filename"] for x in media]

    def get_total_pages(self, per_page=30):
        """Fetch the total page count from the API."""
        url = f"{self.host}/media/search"
        params = {
            "per_page": per_page,
            "page": 1,
            "fields": "id",
        }

        try:
            resp = self.session.get(
                url,
                params=params,
                headers=self.default_headers(),
                cookies=self.default_cookies(),
                timeout=DEFAULT_TIMEOUT,
            )
        except requests.RequestException:
            return 0

        if resp.status_code != 200:
            return 0

        content = resp.json()
        return content.get("_pages", {}).get("total_pages", 0)

    def get_media(self, start_page=1, pages=sys.maxsize, per_page=30):
        url = f"{self.host}/media/search"

        output_media = {}
        total_pages = 0
        current_page = start_page
        while True:
            params = {
                "per_page": per_page,
                "page": current_page,
                "fields": "id,created_at,content_title,filename,file_extension",
            }

            try:
                resp = self.session.get(
                    url,
                    params=params,
                    headers=self.default_headers(),
                    cookies=self.default_cookies(),
                    timeout=DEFAULT_TIMEOUT,
                )
            except requests.RequestException:
                return []

            if resp.status_code != 200:
                return []

            content = resp.json()
            if total_pages == 0:
                total_pages = content.get("_pages", {}).get("total_pages", 0)

            output_media[current_page] = content.get("_embedded", {}).get("media", [])

            if current_page >= total_pages or current_page >= (start_page + pages) - 1:
                break

            current_page += 1

        return output_media

    def download_media_ids(self, ids, filepath, progress_mode="inline"):
        if not ids:
            return False

        url = f"{self.host}/media/x/zip/source"
        params = {
            "ids": ",".join(ids),
            "access_token": self.auth_token,
        }

        os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
        temp_filepath = f"{filepath}.part"

        for attempt in range(1, DOWNLOAD_STREAM_MAX_ATTEMPTS + 1):
            downloaded_size = 0
            try:
                with self.session.get(
                    url,
                    params=params,
                    headers=self.default_headers(),
                    cookies=self.default_cookies(),
                    stream=True,
                    timeout=DEFAULT_TIMEOUT,
                ) as resp:
                    if resp.status_code != 200:
                        return False

                    with open(temp_filepath, "wb") as file:
                        for chunk in resp.iter_content(chunk_size=8192):
                            if not chunk:
                                continue

                            file.write(chunk)
                            downloaded_size += len(chunk)

                            if progress_mode == "inline":
                                progress = ((downloaded_size / 1024) / 1024)
                                print(f"\rdownloaded: {progress:.2f}MB ({downloaded_size}) bytes", end="")

                            if progress_mode == "newline":
                                progress = ((downloaded_size / 1024) / 1024)
                                print(f"downloaded: {progress:.2f}MB ({downloaded_size}) bytes")

                os.replace(temp_filepath, filepath)
                if progress_mode != "noline":
                    print("\ndownload completed!")
                return True
            except (OSError, requests.RequestException):
                if os.path.exists(temp_filepath):
                    try:
                        os.remove(temp_filepath)
                    except OSError:
                        pass

                if attempt >= DOWNLOAD_STREAM_MAX_ATTEMPTS:
                    return False

                if progress_mode != "noline":
                    print(f"\ndownload interrupted, retrying ({attempt}/{DOWNLOAD_STREAM_MAX_ATTEMPTS - 1})...")
                time.sleep(min(2 ** (attempt - 1), 5))

        return False

    def load_download_manifest(self, manifest_path):
        """Load the download manifest from disk."""
        if os.path.exists(manifest_path):
            try:
                with open(manifest_path, "r") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {"downloaded_ids": [], "files": {}}
        return {"downloaded_ids": [], "files": {}}

    def save_download_manifest(self, manifest_path, manifest):
        """Save the download manifest to disk."""
        os.makedirs(os.path.dirname(manifest_path) or ".", exist_ok=True)
        with open(manifest_path, "w") as f:
            json.dump(manifest, f, indent=2)

    def is_downloaded(self, media_id, manifest_path):
        """Check if a media ID has already been downloaded."""
        manifest = self.load_download_manifest(manifest_path)
        return media_id in manifest.get("downloaded_ids", [])

    def mark_downloaded(self, ids, manifest_path):
        """Mark media IDs as downloaded in the manifest."""
        manifest = self.load_download_manifest(manifest_path)
        for media_id in ids:
            if media_id not in manifest.get("downloaded_ids", []):
                manifest.setdefault("downloaded_ids", []).append(media_id)
        self.save_download_manifest(manifest_path, manifest)

    def scan_media_for_index(self, per_page=100):
        """Page through all media fetching only id+created_at.

        Returns a dict with:
          dates       – {date_str: [id, ...]}
          total_items – total clips scanned
          total_pages – number of API pages consumed
        Nothing is downloaded.
        """
        url = f"{self.host}/media/search"
        dates: dict = {}
        id_sizes: dict = {}
        total_items = 0
        page = 1
        total_pages = None

        requests_made = 0

        while True:
            params = {
                "per_page": per_page,
                "page": page,
                "fields": "id,created_at,file_size",
            }
            try:
                resp = self.session.get(
                    url,
                    params=params,
                    headers=self.default_headers(),
                    cookies=self.default_cookies(),
                    timeout=DEFAULT_TIMEOUT,
                )
            except requests.RequestException as exc:
                return {
                    "success": False,
                    "error": f"Network error while listing GoPro media: {exc}",
                    "dates": dates,
                    "id_sizes": id_sizes,
                    "total_items": total_items,
                    "total_pages": total_pages or 0,
                }

            requests_made += 1

            # Some accounts reject very large page sizes; retry first page with a safer size.
            if resp.status_code == 400 and page == 1 and per_page > 30:
                per_page = 30
                continue

            if resp.status_code != 200:
                detail = ""
                try:
                    payload = resp.json()
                    detail = payload.get("message") or payload.get("error") or ""
                except ValueError:
                    detail = (resp.text or "").strip()

                error_message = f"GoPro media listing failed with HTTP {resp.status_code}."
                if detail:
                    error_message += f" {detail[:180]}"

                return {
                    "success": False,
                    "error": error_message,
                    "http_status": resp.status_code,
                    "dates": dates,
                    "id_sizes": id_sizes,
                    "total_items": total_items,
                    "total_pages": total_pages or 0,
                }

            try:
                content = resp.json()
            except ValueError:
                return {
                    "success": False,
                    "error": "GoPro media listing returned invalid JSON.",
                    "dates": dates,
                    "id_sizes": id_sizes,
                    "total_items": total_items,
                    "total_pages": total_pages or 0,
                }

            if total_pages is None:
                total_pages = content.get("_pages", {}).get("total_pages", 0)

            for item in content.get("_embedded", {}).get("media", []):
                item_id = item.get("id", "")
                if not item_id:
                    continue
                created_at = item.get("created_at") or ""
                file_size = item.get("file_size") or 0
                # ISO 8601 like "2024-01-15T10:30:00.000Z" → take first 10 chars
                date_str = created_at[:10] if len(created_at) >= 10 else "unknown"
                dates.setdefault(date_str, []).append(item_id)
                try:
                    id_sizes[item_id] = int(file_size)
                except (TypeError, ValueError):
                    id_sizes[item_id] = 0
                total_items += 1

            if page >= (total_pages or 0):
                break
            page += 1

        return {
            "success": True,
            "dates": dates,
            "id_sizes": id_sizes,
            "total_items": total_items,
            "total_pages": total_pages or 0,
            "requests_made": requests_made,
        }
