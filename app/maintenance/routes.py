"""Haarisah: catalogue maintenance (routes).

Add this slice's endpoints to bp, e.g.:

    @bp.get("/games/<game_id>/things")
    def list_things(game_id):
        ...

Errors: raise ApiError(code, message, field) from app.errors.
"""

from flask import Blueprint

bp = Blueprint("maintenance", __name__)  # registered in create_app() in app/__init__.py
