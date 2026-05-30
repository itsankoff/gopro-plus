import os
import sys
import argparse
import signal
import readchar
from gopro_plus.client import GoProPlus


def handler(signum, frame):
    print("\ninterrupting the process. do you really want to exit? (y/n) ")

    res = readchar.readchar()
    if res == 'y':
        print("stopping the process!")
        exit(1)
    else:
        print("continue executing...")


def main():
    # Set up signal handling and stdout for interactive CLI
    try:
        sys.stdout = open(1, "w", encoding="utf-8", closefd=False)
    except (OSError, ValueError):
        # Fallback if file descriptor 1 is not available (e.g., in certain Docker contexts)
        pass
    
    try:
        signal.signal(signal.SIGINT, handler)
    except (OSError, ValueError):
        # Signal handling may fail in certain environments
        pass
    
    actions = ["list", "download"]
    progress_modes = ["inline", "newline", "noline"]

    parser = argparse.ArgumentParser(prog="gopro")
    parser.add_argument("--action", help="action to execute. supported actions: {}".format(",".join(actions)), choices=actions, default="download")
    parser.add_argument("--pages", nargs="?", help="number of pages to iterate over", type=int, default=sys.maxsize)
    parser.add_argument("--per-page", nargs="?", help="number of items per page", type=int, default=30)
    parser.add_argument("--start-page", nargs="?", help="starting page", type=int, default=1)
    parser.add_argument("--download-path", help="path to store the download zip", default="./download")
    parser.add_argument("--progress-mode", help="showing download progress. supported modes: {}".format(",".join(progress_modes)), choices=progress_modes, default=progress_modes[0])

    args = parser.parse_args()

    if args.pages < 1:
        parser.error("--pages must be >= 1")

    if args.per_page < 1:
        parser.error("--per-page must be >= 1")

    if args.start_page < 1:
        parser.error("--start-page must be >= 1")

    if "AUTH_TOKEN" not in os.environ:
        print("invalid AUTH_TOKEN env variable set")
        return

    if "USER_ID" not in os.environ:
        print("invalid USER_ID env variable set")
        return

    auth_token = os.environ["AUTH_TOKEN"]
    user_id = os.environ["USER_ID"]
    gpp = GoProPlus(auth_token, user_id)
    if not gpp.validate():
        return -1

    media_pages = gpp.get_media(start_page=args.start_page, pages=args.pages, per_page=args.per_page)
    if not media_pages:
        print('failed to get media')
        return -1

    for page, media in media_pages.items():
        filenames = gpp.get_filenames_from_media(media)
        print("listing page({}) media({})".format(page, filenames))

        if args.action == "download":
            filepath = os.path.join(args.download_path, f"{page}_page.zip")
            ids = gpp.get_ids_from_media(media)
            gpp.download_media_ids(ids, filepath, progress_mode=args.progress_mode)


if __name__ == "__main__":
    main()
