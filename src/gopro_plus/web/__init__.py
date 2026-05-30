"""Flask web application for GoPro Plus."""

import os
from .app import app, create_app


def run():
    """Entry point for running the web app."""
    host = os.environ.get("WEB_UI_HOST", "127.0.0.1")
    port = int(os.environ.get("WEB_UI_PORT", "8080"))
    app.run(host=host, port=port, debug=False)


__all__ = ["app", "create_app", "run"]
