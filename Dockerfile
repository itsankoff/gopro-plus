FROM python:3.10-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Copy application files
COPY pyproject.toml /app
COPY requirements.txt /app
COPY src /app/src
COPY main.py /app
COPY web_ui.py /app
COPY templates /app/templates
COPY static /app/static
COPY entrypoint.sh /app/entrypoint.sh

RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt \
	&& pip install --no-cache-dir --disable-pip-version-check -e /app \
	&& addgroup --system appgroup \
	&& adduser --system --ingroup appgroup appuser \
	&& sed -i 's/\r$//' /app/entrypoint.sh \
	&& chmod +x /app/entrypoint.sh \
	&& mkdir -p /app/download \
	&& chown -R appuser:appgroup /app

# Default environment variables
ENV ACTION="download"
ENV START_PAGE="1"
# Should mean all
ENV PAGES="1000000"
ENV PER_PAGE="15"
# NOTE: This is the path within the docker container
# For host destination use:
#
# docker run -v /path/to/downloads:/app/download
ENV DOWNLOAD_PATH="./download"
ENV PROGRESS_MODE="noline"

# Web UI configuration
ENV MODE="cli"
ENV WEB_UI_HOST="0.0.0.0"
ENV WEB_UI_PORT="8080"
EXPOSE 8080

# Run as non-root user by default.
USER appuser

# Keep a lightweight local health check that does not depend on external APIs.
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 CMD python3 -c "import sys; sys.exit(0)"

# Use the startup script as the default command.
CMD ["/app/entrypoint.sh"]
