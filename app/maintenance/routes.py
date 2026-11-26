"""Haarisah: catalogue maintenance routes."""

from flask import Blueprint, g, request

from app.auth import login_required, maintainer_required
from app.catalogue.models import Game
from app.errors import ApiError, reject_unknown_fields, require_fields
from app.extensions import db
from app.maintenance.models import CatalogueChange

bp = Blueprint("maintenance", __name__)

ALLOWED_GAME_FIELDS = {"title", "description", "developer", "publisher"}


def game_to_dict(game):
    """Convert a game into a JSON-compatible dictionary."""
    return {
        "id": game.id,
        "title": game.title,
        "description": game.description,
        "developer": game.developer,
        "publisher": game.publisher,
    }


def validate_game_fields(data):
    """Validate supplied game fields before writing to the database."""

    if "title" in data:
        title = data["title"]

        if not isinstance(title, str):
            raise ApiError(422, "title must be a string", "title")

        if not title.strip():
            raise ApiError(422, "title must not be blank", "title")

        if len(title) > 200:
            raise ApiError(
                422,
                "title must be 200 characters or fewer",
                "title",
            )

    for field in ("description", "developer", "publisher"):
        if field in data:
            value = data[field]

            if value is not None and not isinstance(value, str):
                raise ApiError(
                    422,
                    f"{field} must be a string or null",
                    field,
                )

            if field in ("developer", "publisher"):
                if value is not None and len(value) > 255:
                    raise ApiError(
                        422,
                        f"{field} must be 255 characters or fewer",
                        field,
                    )


@bp.post("/games")
@login_required
@maintainer_required
def create_game():
    """Create a new catalogue game as a maintainer."""

    data = request.get_json()

    reject_unknown_fields(data, ALLOWED_GAME_FIELDS)
    require_fields(data, {"title"})
    validate_game_fields(data)

    game = Game()
    game.title = data["title"]
    game.description = data.get("description")
    game.developer = data.get("developer")
    game.publisher = data.get("publisher")

    try:
        db.session.add(game)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return game_to_dict(game), 201


@bp.patch("/games/<game_id>")
@login_required
@maintainer_required
def update_game(game_id):
    """Update a game and record its catalogue changes."""

    try:
        game_id = int(game_id)
    except ValueError:
        raise ApiError(400, "id must be an integer", "id")

    data = request.get_json()

    reject_unknown_fields(data, ALLOWED_GAME_FIELDS)

    if not data:
        raise ApiError(
            400,
            "at least one accepted field is required",
        )

    validate_game_fields(data)

    if game_id < 1 or game_id > 9223372036854775807:
        raise ApiError(404, "game not found", "id")

    game = db.session.get(Game, game_id)

    if game is None:
        raise ApiError(404, "game not found", "id")

    try:
        for field, new_value in data.items():
            old_value = getattr(game, field)

            if old_value != new_value:
                change = CatalogueChange()
                change.game_id = game.id
                change.maintainer_id = g.user.id
                change.field = field
                change.old_value = old_value
                change.new_value = new_value

                setattr(game, field, new_value)

                db.session.add(change)

        db.session.commit()

    except Exception:
        db.session.rollback()
        raise

    return game_to_dict(game), 200
