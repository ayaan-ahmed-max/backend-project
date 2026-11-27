"""Lakhan: catalogue browse, guides and links (routes).

Add this slice's endpoints to bp, e.g.:

    @bp.get("/games/<game_id>/things")
    def list_things(game_id):
        ...

Errors: raise ApiError(code, message, field) from app.errors.
"""

from flask import Blueprint, request
from sqlalchemy import select
from app.catalogue.models import GameGenre, Genre, Game
from app.maintenance.models import GamePlatform, Platform
from app.errors import ApiError
from app.extensions import db
from app.paging import paginate_query
    
bp = Blueprint("catalogue", __name__)  # registered in create_app() in app/__init__.py

@bp.get("/genres")
def list_genres():
    return paginate_query(request, select(Genre).order_by(Genre.id), Genre.to_dict)

@bp.get("/games/<game_id>")
def get_game(game_id):
    try:
        game_id = int(game_id)
    except ValueError:
        raise ApiError(400, "id must be an integer", "id")

    game = db.session.get(Game, game_id)
    if game is None:
        raise ApiError(404, "game not found", "id")

    data = game.to_dict()

    genres = db.session.scalars(
        select(Genre)
        .join(GameGenre, GameGenre.genre_id == Genre.id)
        .where(GameGenre.game_id == game_id)
        .order_by(Genre.id)
    ).all()

    platforms = db.session.execute(
        select(Platform, GamePlatform.release_date)
        .join(GamePlatform, GamePlatform.platform_id == Platform.id)
        .where(GamePlatform.game_id == game_id)
        .order_by(Platform.id)
    ).tuples().all()

    data["genres"] = [g.to_dict() for g in genres]
    data["platforms"] = [
        {
            "id": p.id,
            "name": p.name,
            "release_date": release_date.isoformat() if release_date is not None else None,
        }
        for p, release_date in platforms
    ]
    data["average_rating"] = None  # TODO: needs the reviews model

    return data
