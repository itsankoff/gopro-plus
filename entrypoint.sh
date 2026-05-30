#!/bin/bash

set -euo pipefail

# Create the download directory if it doesn't exist
# NOTE: This is the path within the docker container
# For host destination use:
#
# docker run -v /path/to/downloads:/app/download
if [ ! -d "${DOWNLOAD_PATH}" ]; then
  echo "Creating download directory: ${DOWNLOAD_PATH}"
  mkdir -p "${DOWNLOAD_PATH}"
fi

# When a Windows/host folder is bind-mounted, Docker Desktop sets its owner to
# root:root with mode 755, so the non-root appuser cannot write to it.
# If we are running as root, fix the permissions then drop privileges.
if [ "$(id -u)" = "0" ]; then
  chown appuser:appgroup "${DOWNLOAD_PATH}" 2>/dev/null || true
  chmod 775 "${DOWNLOAD_PATH}" 2>/dev/null || true
  exec su appuser -s /bin/sh -- "$0" "$@"
fi

# Start the application based on the MODE
if [ "${MODE:-cli}" = "web-ui" ]; then
  echo "Starting web UI mode..."
  exec python3 web_ui.py
else
  echo "Starting CLI mode..."
  exec python3 main.py --action "${ACTION}" --start-page "${START_PAGE}" --pages "${PAGES}" --per-page "${PER_PAGE}" --download-path "${DOWNLOAD_PATH}" --progress-mode "${PROGRESS_MODE}"
fi
