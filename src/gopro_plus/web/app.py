import os
import secrets
from pathlib import Path

from flask import Flask

from gopro_plus.web.blueprints.download_files import download_files_bp
from gopro_plus.web.blueprints.download_index import download_index_bp
from gopro_plus.web.blueprints.download_tracker import download_tracker_bp
from gopro_plus.web.blueprints.downloads import downloads_bp
from gopro_plus.web.blueprints.home import home_bp
from gopro_plus.web.blueprints.setup import setup_bp
from gopro_plus.web.blueprints.system import system_bp

_HERE = Path(__file__).resolve().parent          # .../src/gopro_plus/web
_ROOT = _HERE.parent.parent.parent               # .../  (project root)


def create_app() -> Flask:
    flask_app = Flask(
        __name__,
        template_folder=str(_ROOT / "templates"),
        static_folder=str(_ROOT / "static"),
    )
    flask_app.config["SECRET_KEY"] = os.environ.get("WEB_UI_SECRET") or secrets.token_urlsafe(32)

    flask_app.register_blueprint(home_bp)
    flask_app.register_blueprint(setup_bp)
    flask_app.register_blueprint(downloads_bp)
    flask_app.register_blueprint(download_index_bp)
    flask_app.register_blueprint(download_tracker_bp)
    flask_app.register_blueprint(download_files_bp)
    flask_app.register_blueprint(system_bp)

    return flask_app


app = create_app()
