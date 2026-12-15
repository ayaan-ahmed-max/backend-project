"""Lakhan: catalogue browse, guides and links (routes).

Add this slice's endpoints to bp, e.g.:

    @bp.get("/games/<game_id>/things")
    def list_things(game_id):
        ...

Errors: raise ApiError(code, message, field) from app.errors.
"""

from flask import Blueprint, g, request
from sqlalchemy import select
from app.auth import login_required
from app.catalogue.models import GameGenre, Genre, Game, UserContent
from app.maintenance.models import GamePlatform, Platform
from app.errors import ApiError, reject_unknown_fields, require_fields
from app.extensions import db
from app.paging import paginate_query
from app.reviews.routes import get_rating
    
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
    rating = get_rating(game_id)
    data["average_rating"] = rating["average_rating"]
    data["review_count"] = rating["review_count"]

    return data


@bp.get("/games/<game_id>/content")
def get_game_content(game_id):
    try:
        game_id = int(game_id)
    except ValueError:
        raise ApiError(400, "id must be an integer", "id")

    game = db.session.get(Game, game_id)
    if game is None:
        raise ApiError(404, "game not found", "id")
    
    return paginate_query(request, select(UserContent).where(UserContent.game_id == game_id).order_by(UserContent.created_at, UserContent.id), UserContent.to_dict)

@bp.post("/games/<game_id>/content")
@login_required
def post_game_content(game_id):
    try:
        game_id = int(game_id)
    except ValueError:
        raise ApiError(400, "id must be an integer", "id")

    game = db.session.get(Game, game_id)
    if game is None:
        raise ApiError(404, "game not found", "id")

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "request body must be a JSON object")
    reject_unknown_fields(data, ("type", "title", "body", "url"))
    require_fields(data, ("type", "title"))

    content_type = data["type"]
    title = data["title"]
    body = data.get("body")
    url = data.get("url")

    if content_type not in ("guide", "screenshot", "video"):
        raise ApiError(422, "type must be guide, screenshot or video", "type")

    if not isinstance(title, str):
        raise ApiError(400, "title must be a string", "title")
    title = title.strip()
    if not title:
        raise ApiError(422, "title must not be empty", "title")
    if len(title) > 200:
        raise ApiError(422, "title must be 200 characters or fewer", "title")

    if body is not None and not isinstance(body, str):
        raise ApiError(400, "body must be a string", "body")
    if url is not None and not isinstance(url, str):
        raise ApiError(400, "url must be a string", "url")

    if content_type == "guide" and not body:
        raise ApiError(422, "a guide must have a body", "body")

    if content_type in ("screenshot", "video") and not url:
        raise ApiError(422, f"a {content_type} must have a url", "url")

    if url and not url.startswith("https://"):
        raise ApiError(422, "url must start with https://", "url")

    content = UserContent(
        user_id=g.user.id,
        game_id=game_id,
        type=content_type,
        title=title,
        body=body,
        url=url,
    )
    db.session.add(content)
    db.session.commit()

    return content.to_dict(), 201

@bp.delete("/content/<content_id>")
@login_required
def delete_content(content_id):
    try:
        content_id = int(content_id)
    except ValueError:
        raise ApiError(400, "id must be an integer", "id")

    content = db.session.get(UserContent, content_id)
    if content is None:
        raise ApiError(404, "content not found", "id")

    if not (g.user.id == content.user_id or g.user.role == "maintainer"):
        raise ApiError(403, "you can only delete your own content", None)

    db.session.delete(content)
    db.session.commit()

    return "", 204

@bp.get("/games")
def list_games():
    query = select(Game)

    title = request.args.get("title")
    if title:
        query = query.where(Game.title.ilike(f"%{title}%"))

    try:
        genre_id_raw = request.args.get("genre")
        if genre_id_raw is not None:
            genre_id = int(genre_id_raw)
            query = query.where(Game.id.in_(
                        select(GameGenre.game_id).join(Genre).where(Genre.id == genre_id)
                    ))
    except (ValueError, TypeError):
        raise ApiError(400, "genre must be an integer", "genre")

    try:
        platform_id_raw = request.args.get("platform")
        if platform_id_raw is not None:
            platform_id = int(platform_id_raw)
            query = query.where(Game.id.in_(
                    select(GamePlatform.game_id).join(Platform).where(Platform.id == platform_id)
                ))
    except (ValueError, TypeError):
        raise ApiError(400, "platform must be an integer", "platform")

    return paginate_query(request, query.order_by(Game.id), Game.to_summary_dict)
