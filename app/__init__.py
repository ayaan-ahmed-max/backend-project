import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, redirect, send_from_directory

from app.errors import register_error_handlers
from app.extensions import db

# One folder per slice; each has models.py and routes.py (with a blueprint called bp)
SLICES = [
    "users",        # Ayaan
    "catalogue",    # Lakhan
    "maintenance",  # Haarisah
    "collection",   # Lee
    "reviews",      # Zeeshan
    "social",       # Husray
    "forums",       # Victor
]

# Lee's browser client (HTML, CSS and JavaScript), served by Flask so it needs no setup of its own
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


def create_app(test_config=None):
    """Build and return the Flask app.

    test_config lets tests pass their own settings, e.g. an in-memory database:
        create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    """
    load_dotenv()  # reads .env (copied from .env.example) into the environment

    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")  # signs the login tokens
    # A relative SQLite path is created inside the instance/ folder (git-ignored)
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///games.db")
    app.json.sort_keys = False  # keep JSON fields in the order we build them

    if test_config:
        app.config.update(test_config)

    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is not set: copy .env.example to .env and fill it in")

    db.init_app(app)
    register_error_handlers(app)  # every error, ours or Flask's, uses the shared error format

    from importlib import import_module

    for name in SLICES:
        import_module(f"app.{name}.models")  # so db.create_all() in seed.py knows every table
        routes = import_module(f"app.{name}.routes")
        app.register_blueprint(routes.bp)

    register_frontend(app)

    return app


def register_frontend(app):
    """Serve the browser client at /ui/, from the same address as the API.

    Same address means the browser needs no CORS, and `python run.py` is the only step.
    """

    @app.get("/")
    def home():
        return redirect("/ui/")  # opening http://127.0.0.1:5000 goes straight to the site

    @app.get("/ui/")  # /ui without the slash is redirected here by Flask
    @app.get("/ui/<path:filename>")
    def frontend(filename="index.html"):
        # send_from_directory refuses paths that leave the folder, and gives our JSON 404 for a missing file
        return send_from_directory(FRONTEND_DIR, filename)
