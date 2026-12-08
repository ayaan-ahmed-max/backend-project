"""Personal collection routes."""

from datetime import UTC, datetime

from flask import Blueprint, request
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import SQLAlchemyError

from app.auth import check_owner, login_required
from app.catalogue.models import Game
from app.collection.models import CollectionEntry
from app.errors import ApiError, reject_unknown_fields, require_fields
from app.extensions import db
from app.paging import get_page_args, paginate_query
from app.users.models import User

bp = Blueprint("collection", __name__)

STATUSES = ("owned", "played", "wanted")
STATUS_ERROR = "status must be owned, played or wanted"
MAX_SQLITE_INTEGER = 2**63 - 1


def _parse_id(value, field):
    try:
        return int(value)
    except ValueError:
        raise ApiError(400, f"{field} must be an integer", field) from None


def _find_by_id(model, identifier):
    if -MAX_SQLITE_INTEGER - 1 <= identifier <= MAX_SQLITE_INTEGER:
        return db.session.get(model, identifier)
    return None


def _entry_data(entry):
    return {
        "user_id": entry.user_id,
        "game_id": entry.game_id,
        "status": entry.status,
    }


@bp.put("/users/<user_id>/collection/<game_id>")
@login_required
def update_collection_entry(user_id, game_id):
    """Add a game to the caller's collection or set its current status."""
    data = request.get_json()
    reject_unknown_fields(data, ("status",))
    require_fields(data, ("status",))
    user_id = _parse_id(user_id, "user_id")
    game_id = _parse_id(game_id, "game_id")

    status = data["status"]
    if not isinstance(status, str):
        raise ApiError(400, "status must be a string", "status")
    if status not in STATUSES:
        raise ApiError(422, STATUS_ERROR, "status")

    if _find_by_id(Game, game_id) is None:
        raise ApiError(404, "game not found", "game_id")
    if _find_by_id(User, user_id) is None:
        raise ApiError(404, "user not found", "id")
    check_owner(user_id, "you can only change your own collection")

    # Use the unique pair to resolve concurrent creates in the database.
    add_entry = (
        insert(CollectionEntry)
        .values(user_id=user_id, game_id=game_id, status=status)
        .on_conflict_do_nothing(index_elements=[CollectionEntry.user_id, CollectionEntry.game_id])
        .returning(CollectionEntry)
    )
    try:
        entry = db.session.execute(add_entry).scalar_one_or_none()
        created = entry is not None
        if entry is None:
            query = db.select(CollectionEntry).filter_by(user_id=user_id, game_id=game_id)
            entry = db.session.execute(query).scalar_one()
            if entry.status != status:
                entry.status = status
                entry.updated_at = datetime.now(UTC).replace(tzinfo=None)

        response = _entry_data(entry)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise

    return response, 201 if created else 200


@bp.get("/users/<user_id>/collection")
def list_collection(user_id):
    """List a player's collection, optionally filtered by status."""
    user_id = _parse_id(user_id, "id")
    page, size = get_page_args(request)
    status = request.args.get("status")
    if status is not None and status not in STATUSES:
        raise ApiError(422, STATUS_ERROR, "status")
    if _find_by_id(User, user_id) is None:
        raise ApiError(404, "user not found", "id")

    query = db.select(CollectionEntry).filter_by(user_id=user_id)
    if status is not None:
        query = query.filter_by(status=status)

    # SQLite cannot bind an offset larger than its signed integer range.
    if (page - 1) * size > MAX_SQLITE_INTEGER:
        total = db.session.scalar(db.select(db.func.count()).select_from(query.subquery()))
        return {"items": [], "page": page, "size": size, "total": total}

    return paginate_query(request, query.order_by(CollectionEntry.id), _entry_data)


@bp.delete("/users/<user_id>/collection/<game_id>")
@login_required
def delete_collection_entry(user_id, game_id):
    """Remove one game from the owner's collection."""
    # Validate the path IDs before querying SQLite.
    user_id = _parse_id(user_id, "user_id")
    game_id = _parse_id(game_id, "game_id")
    if any(not -MAX_SQLITE_INTEGER - 1 <= value <= MAX_SQLITE_INTEGER
           for value in (user_id, game_id)):
        raise ApiError(404, "collection entry not found", "game_id")

    # The D2 validation order checks entry existence before ownership.
    pair = (CollectionEntry.user_id == user_id, CollectionEntry.game_id == game_id)
    entry_id = db.session.scalar(db.select(CollectionEntry.id).where(*pair))
    if entry_id is None:
        raise ApiError(404, "collection entry not found", "game_id")
    check_owner(user_id, "you can only change your own collection")

    try:
        # RETURNING lets a second, overlapping DELETE detect that the row is gone.
        delete_entry = db.delete(CollectionEntry).where(*pair).returning(CollectionEntry.id)
        deleted_id = db.session.execute(delete_entry).scalar_one_or_none()
        if deleted_id is None:
            db.session.rollback()
            raise ApiError(404, "collection entry not found", "game_id")
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise

    return "", 204
