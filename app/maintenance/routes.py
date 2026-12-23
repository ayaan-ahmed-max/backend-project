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

# Restrict editable fields to prevent assignment of protected attributes.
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

    # PATCH validates supplied fields only; POST requires title separately.
    if "title" in data:
        title = data["title"]

        if not isinstance(title, str):
            raise ApiError(400, "title must be a string", "title")

        # A correctly typed string that violates a value rule returns 422.
        if not title.strip():
            raise ApiError(422, "title must not be blank", "title")

        if len(title) > 200:
            raise ApiError(
                422,
                "title must be 200 characters or fewer",
                "title",
            )

    # Optional fields accept null; developer and publisher have length limits.
    for field in ("description", "developer", "publisher"):
        if field in data:
            value = data[field]

            if value is not None and not isinstance(value, str):
                raise ApiError(
                    400,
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
# Authenticate first (401), then check maintainer permissions (403).
@login_required
@maintainer_required
def create_game():
    """Create a new catalogue game as a maintainer."""

    data = request.get_json()

    reject_unknown_fields(data, ALLOWED_GAME_FIELDS)
    # Missing required fields and unexpected fields return 400.
    require_fields(data, {"title"})
    validate_game_fields(data)

    # Construct the database record only after validation succeeds.
    game = Game()
    game.title = data["title"]
    game.description = data.get("description")
    game.developer = data.get("developer")
    game.publisher = data.get("publisher")

    try:
        # Stage the new game before committing the transaction.
        db.session.add(game)
        db.session.commit()
    except Exception:
        # Roll back incomplete writes before shared error handling responds.
        db.session.rollback()
        raise

    # 201 confirms that a new catalogue resource was created.
    return game_to_dict(game), 201


@bp.patch("/games/<game_id>")
# Authenticate first (401), then check maintainer permissions (403).
@login_required
@maintainer_required
def update_game(game_id):
    """Update a game and record its catalogue changes."""

    try:
        game_id = int(game_id)
    except ValueError:
        # A malformed identifier is a request error, not a missing resource.
        raise ApiError(400, "id must be an integer", "id")

    data = request.get_json()

    reject_unknown_fields(data, ALLOWED_GAME_FIELDS)

    # An empty PATCH contains no accepted operation and returns 400.
    if not data:
        raise ApiError(
            400,
            "at least one accepted field is required",
        )

    validate_game_fields(data)

    # Reject IDs outside SQLite's valid positive integer range.
    if game_id < 1 or game_id > 9223372036854775807:
        raise ApiError(404, "game not found", "id")

    game = db.session.get(Game, game_id)

    # A valid identifier with no matching record returns 404.
    if game is None:
        raise ApiError(404, "game not found", "id")

    try:
        # Compare supplied values with stored values before updating.
        for field, new_value in data.items():
            old_value = getattr(game, field)

            # Record actual changes only, avoiding misleading no-op history.
            if old_value != new_value:
                change = CatalogueChange()
                change.game_id = game.id
                # Attribute the change to the authenticated maintainer.
                change.maintainer_id = g.user.id
                change.field = field
                change.old_value = old_value
                change.new_value = new_value

                # Stage the game update and its history in the same transaction.
                setattr(game, field, new_value)

                db.session.add(change)

        db.session.commit()

    except Exception:
        # Roll back incomplete writes before shared error handling responds.
        db.session.rollback()
        raise

    # 200 returns the updated representation of an existing game.
    return game_to_dict(game), 200


# Platform discovery is public and does not require authentication.
@bp.get("/platforms")
def list_platforms():
    """Return a paginated list of available gaming platforms."""

    return paginate_query(
        request,
        # Stable ordering makes pagination predictable.
        db.select(Platform).order_by(Platform.id),
        lambda platform: {
            "id": platform.id,
            "name": platform.name,
        },
    )


@bp.get("/games/<game_id>/history")
# Authenticate first (401), then check maintainer permissions (403).
@login_required
@maintainer_required
def get_game_history(game_id):
    """Return paginated catalogue changes for an existing game."""

    try:
        game_id = int(game_id)
    except ValueError:
        # A malformed identifier is a request error, not a missing resource.
        raise ApiError(400, "id must be an integer", "id")

    # Validate pagination before looking up the requested game.
    get_page_args(request)

    # Reject IDs outside SQLite's valid positive integer range.
    if game_id < 1 or game_id > 9223372036854775807:
        raise ApiError(404, "game not found", "id")

    game = db.session.get(Game, game_id)

    # A valid identifier with no matching record returns 404.
    if game is None:
        raise ApiError(404, "game not found", "id")

    return paginate_query(
        request,
        db.select(CatalogueChange)
        # Restrict results to history belonging to this game.
        .where(CatalogueChange.game_id == game_id)
        # Change IDs provide stable ordering for paginated history.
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
# Authenticate first (401), then check maintainer permissions (403).
@login_required
@maintainer_required
def delete_game(game_id):
    """Delete a game unless protected dependent records exist."""

    try:
        game_id = int(game_id)
    except ValueError:
        # A malformed identifier is a request error, not a missing resource.
        raise ApiError(400, "id must be an integer", "id")

    # Reject IDs outside SQLite's valid positive integer range.
    if game_id < 1 or game_id > 9223372036854775807:
        raise ApiError(404, "game not found", "id")

    game = db.session.get(Game, game_id)

    # A valid identifier with no matching record returns 404.
    if game is None:
        raise ApiError(404, "game not found", "id")

    try:
        # Foreign keys cascade catalogue links and protect dependent player data.
        db.session.delete(game)
        db.session.commit()

    except IntegrityError as error:
        # Restore the transaction before reporting a dependency conflict.
        db.session.rollback()

        # A dependency conflict returns 409 rather than deleting protected data.
        if "FOREIGN KEY constraint failed" in str(error.orig):
            raise ApiError(
                409,
                "game cannot be deleted while dependent records exist",
                "id",
            ) from error

        raise

    except Exception:
        # Roll back incomplete writes before shared error handling responds.
        db.session.rollback()
        raise

    # Successful deletion returns 204 without a response body.
    return "", 204


# Explicit parsing gives malformed identifiers a 400 rather than a routing 404.
def parse_platform_route_ids(game_id, platform_id):
    """Validate both route identifiers before database lookups."""

    try:
        game_id = int(game_id)
    except ValueError:
        # A malformed identifier is a request error, not a missing resource.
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

    # Explicit null deliberately represents an unknown release date.
    if value is None:
        return None

    # Wrong JSON types return 400; invalid date strings return 422.
    if not isinstance(value, str):
        raise ApiError(
            400,
            "release_date must be a string or null",
            "release_date",
        )

    try:
        # Parse the calendar date and enforce canonical YYYY-MM-DD formatting.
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


# Check SQLite integer bounds and return 404 for missing resources.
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

    # Distinguish an existing link without a date from an absent link.
    if link.release_date is None:
        return "linked, no date"

    return f"linked, {link.release_date.isoformat()}"


def record_platform_change(
    game_id, platform_id, old_value, new_value
):
    """Record a platform change unless the state is unchanged."""

    # Repeating an unchanged PUT must not create another audit record.
    if old_value == new_value:
        return

    change = CatalogueChange()
    change.game_id = game_id
    change.maintainer_id = g.user.id
    # Identify which platform association was changed.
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
# Authenticate first (401), then check maintainer permissions (403).
@login_required
@maintainer_required
def put_game_platform(game_id, platform_id):
    """Create or update a game-platform association."""

    game_id, platform_id = parse_platform_route_ids(
        game_id, platform_id
    )

    data = request.get_json()

    reject_unknown_fields(data, {"release_date"})
    # Requiring the key prevents accidental clearing of a known date.
    require_fields(data, {"release_date"})

    release_date = validate_release_date(
        data["release_date"]
    )

    get_platform_resources(game_id, platform_id)

    link = db.session.get(
        GamePlatform, (game_id, platform_id)
    )

    old_value = platform_link_value(link)
    # Existing associations return 200; newly created associations return 201.
    status = 200

    try:
        if link is None:
            link = GamePlatform()
            link.game_id = game_id
            link.platform_id = platform_id
            db.session.add(link)
            # The composite primary key prevents duplicate associations.
            status = 201

        link.release_date = release_date

        # Compare the final association state with its original state.
        new_value = platform_link_value(link)

        # Persist the association and audit record atomically.
        record_platform_change(
            game_id,
            platform_id,
            old_value,
            new_value,
        )

        db.session.commit()

    except Exception:
        # Roll back incomplete writes before shared error handling responds.
        db.session.rollback()
        raise

    # Return the persisted association with its creation or update status.
    return platform_link_to_dict(link), status


@bp.delete("/games/<game_id>/platforms/<platform_id>")
# Authenticate first (401), then check maintainer permissions (403).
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

    # Both resources may exist without a link; a missing link returns 404.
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

        # Delete only the association, preserving the game and platform.
        # Commit the removal and its history together.
        db.session.delete(link)
        db.session.commit()

    except Exception:
        # Roll back incomplete writes before shared error handling responds.
        db.session.rollback()
        raise

    # Successful deletion returns 204 without a response body.
    return "", 204
