"""Lakhan: catalogue browse, guides and links (routes).

Add this slice's endpoints to bp, e.g.:

    @bp.get("/games/<game_id>/things")
    def list_things(game_id):
        ...

Errors: raise ApiError(code, message, field) from app.errors.
"""

from flask import Blueprint, request
from app.catalogue.models import Genre
from app.errors import ApiError
from app.extensions import db
from app.paging import paginate_query
    
bp = Blueprint("catalogue", __name__)  # registered in create_app() in app/__init__.py

@bp.get("/genres")
def list_genres():
    return paginate_query(request, db.select(Genre).order_by(Genre.id), Genre.to_dict)