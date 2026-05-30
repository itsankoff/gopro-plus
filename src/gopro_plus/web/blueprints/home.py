from flask import Blueprint

from gopro_plus.web.context import render_page

home_bp = Blueprint("home", __name__)


@home_bp.get("/")
def index():
    return render_page(
        "home.html",
        active_page="home",
        page_title="Simple, safe downloads for desktop and Docker",
        page_subtitle="Start here for setup and usage guidance.",
    )
