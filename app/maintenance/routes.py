"""Haarisah: catalogue maintenance routes."""
from datetime import date

from flask import Blueprint, g, request
from sqlalchemy.exc import IntegrityError

from app.auth import login_required, maintainer_required
from app.catalogue.models import Game
from app.errors import ApiError, reject_unknown_fields, require_fields
from app.extensions import db
from app.maintenance.models import CatalogueChange, GamePlatform, Platform
from app.paging import get_page_args, paginate_query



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


@bp.get("/platforms")
def list_platforms():
    """Return a paginated list of available gaming platforms."""

    return paginate_query(
        request,
        db.select(Platform).order_by(Platform.id),
        lambda platform: {
            "id": platform.id,
            "name": platform.name,
        },
    )


@bp.get("/games/<game_id>/history")
@login_required
@maintainer_required
def get_game_history(game_id):
    """Return paginated catalogue changes for an existing game."""

    try:
        game_id = int(game_id)
    except ValueError:
        raise ApiError(400, "id must be an integer", "id")

    get_page_args(request)

    if game_id < 1 or game_id > 9223372036854775807:
        raise ApiError(404, "game not found", "id")

    game = db.session.get(Game, game_id)

    if game is None:
        raise ApiError(404, "game not found", "id")

    return paginate_query(
        request,
        db.select(CatalogueChange)
        .where(CatalogueChange.game_id == game_id)
        .order_by(CatalogueChange.id),
        lambda change: {
            "id": change.id,
            "game_id": change.game_id,
            "maintainer_id": change.maintainer_id,
            "field": change.field,
            "old_value": change.old_value,
            "new_value": change.new_value,
            "changed_at": change.changed_at.isoformat() + "Z",
        },
    )


@bp.delete("/games/<game_id>")
@login_required
@maintainer_required
def delete_game(game_id):
    """Delete a game unless protected dependent records exist."""

    try:
        game_id = int(game_id)
    except ValueError:
        raise ApiError(400, "id must be an integer", "id")

    if game_id < 1 or game_id > 9223372036854775807:
        raise ApiError(404, "game not found", "id")

    game = db.session.get(Game, game_id)

    if game is None:
        raise ApiError(404, "game not found", "id")

    try:
        db.session.delete(game)
        db.session.commit()

    except IntegrityError as error:
        db.session.rollback()

        if "FOREIGN KEY constraint failed" in str(error.orig):
            raise ApiError(
                409,
                "game cannot be deleted while dependent records exist",
                "id",
            ) from error

        raise

    except Exception:
        db.session.rollback()
        raise

    return "", 204


def parse_platform_route_ids(game_id, platform_id):
    """Validate both route identifiers before database lookups."""

    try:
        game_id = int(game_id)
    except ValueError:
        raise ApiError(400, "id must be an integer", "id")

    try:
        platform_id = int(platform_id)
    except ValueError:
        raise ApiError(
            400,
            "platform_id must be an integer",
            "platform_id",
        )

    return game_id, platform_id


def validate_release_date(value):
    """Accept an explicit null or a valid YYYY-MM-DD date."""

    if value is None:
        return None

    if not isinstance(value, str):
        raise ApiError(
            422,
            "release_date must use YYYY-MM-DD format",
            "release_date",
        )

    try:
        parsed_date = date.fromisoformat(value)

        if parsed_date.isoformat() != value:
            raise ValueError

    except ValueError:
        raise ApiError(
            422,
            "release_date must use YYYY-MM-DD format",
            "release_date",
        )

    return parsed_date


def get_platform_resources(game_id, platform_id):
    """Check that the game exists before checking the platform."""

    if (
        game_id < 1
        or game_id > 9223372036854775807
        or db.session.get(Game, game_id) is None
    ):
        raise ApiError(404, "game not found", "id")

    if (
        platform_id < 1
        or platform_id > 9223372036854775807
        or db.session.get(Platform, platform_id) is None
    ):
        raise ApiError(
            404,
            "platform not found",
            "platform_id",
        )


def platform_link_value(link):
    """Represent association state unambiguously in history."""

    if link is None:
        return "not linked"

    if link.release_date is None:
        return "linked, no date"

    return f"linked, {link.release_date.isoformat()}"


def record_platform_change(
    game_id, platform_id, old_value, new_value
):
    """Record a platform change unless the state is unchanged."""

    if old_value == new_value:
        return

    change = CatalogueChange()
    change.game_id = game_id
    change.maintainer_id = g.user.id
    change.field = f"platform {platform_id}"
    change.old_value = old_value
    change.new_value = new_value

    db.session.add(change)


def platform_link_to_dict(link):
    """Convert a game-platform association into JSON."""

    return {
        "game_id": link.game_id,
        "platform_id": link.platform_id,
        "release_date": (
            link.release_date.isoformat()
            if link.release_date is not None
            else None
        ),
    }


@bp.put("/games/<game_id>/platforms/<platform_id>")
@login_required
@maintainer_required
def put_game_platform(game_id, platform_id):
    """Create or update a game-platform association."""

    game_id, platform_id = parse_platform_route_ids(
        game_id, platform_id
    )

    data = request.get_json()

    reject_unknown_fields(data, {"release_date"})
    require_fields(data, {"release_date"})

    release_date = validate_release_date(
        data["release_date"]
    )

    get_platform_resources(game_id, platform_id)

    link = db.session.get(
        GamePlatform, (game_id, platform_id)
    )

    old_value = platform_link_value(link)
    status = 200

    try:
        if link is None:
            link = GamePlatform()
            link.game_id = game_id
            link.platform_id = platform_id
            db.session.add(link)
            status = 201

        link.release_date = release_date

        new_value = platform_link_value(link)

        record_platform_change(
            game_id,
            platform_id,
            old_value,
            new_value,
        )

        db.session.commit()

    except Exception:
        db.session.rollback()
        raise

    return platform_link_to_dict(link), status


@bp.delete("/games/<game_id>/platforms/<platform_id>")
@login_required
@maintainer_required
def delete_game_platform(game_id, platform_id):
    """Remove a game-platform association and record its history."""

    game_id, platform_id = parse_platform_route_ids(
        game_id, platform_id
    )

    get_platform_resources(game_id, platform_id)

    link = db.session.get(
        GamePlatform, (game_id, platform_id)
    )

    if link is None:
        raise ApiError(
            404,
            "game-platform association not found",
            "platform_id",
        )

    old_value = platform_link_value(link)

    try:
        record_platform_change(
            game_id,
            platform_id,
            old_value,
            "not linked",
        )

        db.session.delete(link)
        db.session.commit()

    except Exception:
        db.session.rollback()
        raise

    return "", 204
