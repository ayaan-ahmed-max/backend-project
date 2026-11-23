import os

from dotenv import load_dotenv
from flask import Flask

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

    return app
