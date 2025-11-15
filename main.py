import os
import sys
import json
import argparse
import signal
import readchar
import requests


sys.stdout = open(1, "w", encoding="utf-8", closefd=False)

def handler(signum, frame):
    print("\ninterrupting the process. do you really want to exit? (y/n) ")

    res = readchar.readchar()
    if res == 'y':
        print("stopping the process!")
        exit(1)
    else:
        print("continue executing...")

signal.signal(signal.SIGINT, handler)


class GoProPlus:
    def __init__(self, auth_token=None, user_id=None):
        self.base = "api.gopro.com"
        self.host = "https://{}".format(self.base)
        self.auth_token = auth_token
        self.user_id = user_id

    def default_headers(self):
        return {
            "Accept": "application/vnd.gopro.jk.media+json; version=2.0.0",
            "Accept-Language": "en-US,en;q=0.9,bg;q=0.8,es;q=0.7",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        }

    def default_cookies(self):
        cookies = {}
        if self.auth_token:
            cookies["gp_access_token"] = self.auth_token
        if self.user_id:
            cookies["gp_user_id"] = self.user_id
        return cookies

    def validate(self):
        if not self.auth_token or not self.user_id:
            print("No auth token provided. Skipping validation (public collections don't require auth).")
            return True
        
        url = f"{self.host}/media/user"
        resp = requests.get(
                url,
                headers=self.default_headers(),
                cookies=self.default_cookies(),
        )

        if resp.status_code != 200:
            print("Failed to validate auth token. Issue a new one.")
            print(f"Status code: {resp.status_code}")
            return False

        return True

    def parse_error(self, resp):
        try:
            err = resp.json()
        except:
            err = resp.text
        return err

    def get_ids_from_media(self, media):
        return [x["id"] for x in media]

    def get_filenames_from_media(self, media):
        return [x["filename"] for x in media]

    def get_media(self, start_page=1, pages=sys.maxsize, per_page=30):
        url= "{}/media/search".format(self.host)

        output_media = {}
        total_pages = 0
        current_page = start_page
        while True:
            params = {
                # for all fields check some requests on GoProPlus website requests
                "per_page": per_page,
                "page": current_page,
                "fields": "id,created_at,content_title,filename,file_extension",
            }

            resp = requests.get(
                url,
                params=params,
                headers=self.default_headers(),
                cookies=self.default_cookies()
            )
            if resp.status_code != 200:
                err = self.parse_error(resp)
                print("failed to get media for page {}: {}. try renewing the auth token".format(current_page, err))
                return []

            content = resp.json()
            output_media[current_page] = content["_embedded"]["media"]
            print("page parsed ({}/{})".format(current_page, total_pages))

            if total_pages == 0:
                total_pages = content["_pages"]["total_pages"]

            if current_page >= total_pages or current_page >= (start_page + pages) - 1:
                break

            current_page += 1

        return output_media


    def download_media_ids(self, ids, filepath, progress_mode="inline"):
        url = "{}/media/x/zip/source".format(self.host)
        params = {
            "ids": ",".join(ids),
        }
        if self.auth_token:
            params["access_token"] = self.auth_token

        resp = requests.get(
            url,
            params=params,
            headers=self.default_headers(),
            cookies=self.default_cookies(),
            stream=True)

        if resp.status_code != 200:
            print("request failed with status code: {} and error: {}".format(resp.status_code, self.parse_error(resp)))
            return False

        downloaded_size = 0
        print('downloading to {}'.format(filepath))
        with open(filepath, 'wb') as file:
            # Iterate over the response in chunks 8K chunks
            for chunk in resp.iter_content(chunk_size=8192):
                # Write the chunk to the file
                file.write(chunk)

                # Update the downloaded size
                downloaded_size += len(chunk)
                progress = ((downloaded_size / 1024) / 1024)

                if progress_mode == "inline":
                    # Print the progress
                    print(f"\rdownloaded: {progress:.2f}MB ({downloaded_size}) bytes", end='')

                if progress_mode == "newline":
                    print(f"downloaded: {progress:.2f}MB ({downloaded_size}) bytes")

        print("\ndownload completed!")
        return True

    def get_collection(self, collection_id, start_page=1, pages=sys.maxsize, per_page=30):
        """Fetch collection data by collection ID, handling pagination."""
        url = "{}/media/items/{}".format(self.host, collection_id)
        
        output_items = []
        total_pages = 0
        current_page = start_page
        
        while True:
            params = {
                "per_page": per_page,
                "page": current_page,
            }
            
            resp = requests.get(
                url,
                params=params,
                headers=self.default_headers(),
                cookies=self.default_cookies()
            )
            
            if resp.status_code != 200:
                err = self.parse_error(resp)
                print("failed to get collection {} for page {}: {}".format(collection_id, current_page, err))
                return None
            
            content = resp.json()
            
            # Extract items from the response
            if "items" in content:
                output_items.extend(content["items"])
            elif "item_ids" in content and current_page == start_page:
                # Fallback: if only item_ids are present (first page only), use them
                # Convert item_ids to item-like dicts for consistency
                output_items.extend([{"id": item_id} for item_id in content["item_ids"]])
            
            if total_pages == 0:
                if "_pages" in content:
                    total_pages = content["_pages"]["total_pages"]
                elif "item_ids" in content and current_page == start_page:
                    # Calculate pages from item_ids if _pages not available (first page only)
                    total_items = len(content["item_ids"])
                    total_pages = (total_items + per_page - 1) // per_page if total_items > 0 else 1
                else:
                    total_pages = 1
            
            print("collection page parsed ({}/{})".format(current_page, total_pages))
            
            if current_page >= total_pages or current_page >= (start_page + pages) - 1:
                break
            
            current_page += 1
        
        return output_items

    def get_collection_ids(self, collection_id, start_page=1, pages=sys.maxsize, per_page=30):
        """Get media IDs from a collection. Extracts medium IDs from items (needed for download endpoint)."""
        # Fetch items to extract medium IDs (item_ids contains item IDs, not medium IDs)
        items = self.get_collection(collection_id, start_page=start_page, pages=pages, per_page=per_page)
        if items is None:
            return []
        
        # Extract medium IDs from items (required for download endpoint)
        ids = []
        for item in items:
            if isinstance(item, dict):
                # Check for nested medium.id (required for downloads)
                if "medium" in item and "id" in item["medium"]:
                    ids.append(item["medium"]["id"])
                elif "id" in item:
                    # Fallback to item id if medium not present
                    ids.append(item["id"])
            elif isinstance(item, str):
                # Handle case where items are just ID strings
                ids.append(item)
        
        return ids


def handle_collection(collection_id, action, download_path, start_page, pages, per_page, progress_mode, resume_from_batch=None, max_batch=None):
    """Handle collection-based download/list operations."""
    auth_token = os.environ.get("AUTH_TOKEN")
    user_id = os.environ.get("USER_ID")
    
    gpp = GoProPlus(auth_token=auth_token, user_id=user_id)
    if not gpp.validate():
        return -1
    
    print("fetching collection: {}".format(collection_id))
    ids = gpp.get_collection_ids(
        collection_id,
        start_page=start_page,
        pages=pages,
        per_page=per_page
    )
    
    if not ids:
        print('failed to get collection items or collection is empty')
        return -1
    
    print("found {} items in collection".format(len(ids)))
    
    if action == "download":
        # Split into batches of 30 to avoid 413 errors (matching per_page default)
        batch_size = 30
        batches = [ids[i:i + batch_size] for i in range(0, len(ids), batch_size)]
        
        start_batch = resume_from_batch if resume_from_batch else 1
        if resume_from_batch:
            print("resuming from batch {} (skipping batches 1-{})".format(start_batch, start_batch - 1))
        
        print("downloading {} items in {} batches of up to {} items each".format(len(ids), len(batches), batch_size))
        
        for batch_num, batch_ids in enumerate(batches, 1):
            # Skip batches before resume point
            if batch_num < start_batch:
                print("skipping batch {}/{} (already completed or before resume point)".format(batch_num, len(batches)))
                continue
            
            # Skip batches after max_batch if specified
            if max_batch and batch_num > max_batch:
                print("skipping batch {}/{} (exceeds max-batch limit of {})".format(batch_num, len(batches), max_batch))
                continue
            
            filepath = "{}/collection_{}_batch{}.zip".format(download_path, collection_id, batch_num)
            
            # Check if file already exists and skip if it does
            if os.path.exists(filepath):
                file_size = os.path.getsize(filepath)
                print("skipping batch {}/{} - file already exists ({:.2f}MB)".format(batch_num, len(batches), file_size / (1024 * 1024)))
                continue
            
            print("downloading batch {}/{} ({} items)...".format(batch_num, len(batches), len(batch_ids)))
            if not gpp.download_media_ids(batch_ids, filepath, progress_mode=progress_mode):
                print("batch {} failed! To resume, run with --resume-from-batch {}".format(batch_num, batch_num))
                return -1
    elif action == "list":
        print("collection items: {}".format(ids))
    
    return 0


def handle_media_search(action, download_path, start_page, pages, per_page, progress_mode):
    """Handle media search-based download/list operations."""
    if "AUTH_TOKEN" not in os.environ:
        print("invalid AUTH_TOKEN env variable set")
        return -1

    if "USER_ID" not in os.environ:
        print("invalid USER_ID env variable set")
        return -1

    auth_token = os.environ["AUTH_TOKEN"]
    user_id = os.environ["USER_ID"]
    gpp = GoProPlus(auth_token, user_id)
    if not gpp.validate():
        return -1

    media_pages = gpp.get_media(start_page=start_page, pages=pages, per_page=per_page)
    if not media_pages:
        print('failed to get media')
        return -1

    for page, media in media_pages.items():
        filenames = gpp.get_filenames_from_media(media)
        print("listing page({}) media({})".format(page, filenames))

        if action == "download":
            filepath = "{}/{}_page.zip".format(download_path, page)
            ids = gpp.get_ids_from_media(media)
            gpp.download_media_ids(ids, filepath, progress_mode=progress_mode)
    
    return 0


def main():
    actions = ["list", "download"]
    progress_modes = ["inline", "newline", "noline"]

    parser = argparse.ArgumentParser(prog="gopro")
    parser.add_argument("--action", help="action to execute. supported actions: {}".format(",".join(actions)), default="download")
    parser.add_argument("--collection-id", help="collection ID to download (alternative to --pages/--start-page)", type=str, default=None)
    parser.add_argument("--pages", nargs="?", help="number of pages to iterate over", type=int, default=sys.maxsize)
    parser.add_argument("--per-page", nargs="?", help="number of items per page", type=int, default=30)
    parser.add_argument("--start-page", nargs="?", help="starting page", type=int, default=1)
    parser.add_argument("--download-path", help="path to store the download zip", default="./download")
    parser.add_argument("--progress-mode", help="showing download progress. supported modes: {}".format(",".join(progress_modes)), default=progress_modes[0])
    parser.add_argument("--resume-from-batch", help="resume collection download from this batch number (1-indexed)", type=int, default=None)
    parser.add_argument("--max-batch", help="maximum batch number to download (1-indexed)", type=int, default=None)

    args = parser.parse_args()

    # Handle collection-based download (auth optional)
    if args.collection_id:
        return handle_collection(
            args.collection_id,
            args.action,
            args.download_path,
            args.start_page,
            args.pages,
            args.per_page,
            args.progress_mode,
            args.resume_from_batch,
            args.max_batch
        )

    # Original media search flow (auth required)
    return handle_media_search(
        args.action,
        args.download_path,
        args.start_page,
        args.pages,
        args.per_page,
        args.progress_mode
    )


if __name__ == "__main__":
    main()
