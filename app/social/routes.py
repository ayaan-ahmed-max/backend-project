"""Friend requests and accepted friendships."""

from flask import Blueprint, g, request
from sqlalchemy import and_, delete, or_, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.auth import check_owner, login_required
from app.errors import ApiError, reject_unknown_fields, require_fields
from app.extensions import db
from app.paging import get_page_args, paginate_query
from app.social.models import Friendship
from app.users.models import User

bp = Blueprint("social", __name__)

# SQLite cannot store a primary key outside its signed 64-bit INTEGER range.
SQLITE_INT_MIN = -(2**63)
SQLITE_INT_MAX = 2**63 - 1


def _parse_id(value):
    """Use a string URL parameter so malformed IDs get the agreed 400, not 404."""
    try:
        return int(value)
    except ValueError:
        raise ApiError(400, "id must be an integer", "id") from None


def _find_by_id(model, value):
    """An out-of-range integer cannot exist; avoid a SQLite binding overflow."""
    if not SQLITE_INT_MIN <= value <= SQLITE_INT_MAX:
        return None
    # Parameterised ORM lookup; the caller supplies the resource-specific 404.
    return db.session.get(model, value)


@bp.post("/friends/requests")
@login_required
def send_friend_request():
    """Create a pending request, storing the pair in increasing ID order."""
    data = request.get_json()

    # 400: validate the object's shape and type before checking its values.
    reject_unknown_fields(data, ("user_id",))
    require_fields(data, ("user_id",))
    if type(data["user_id"]) is not int:  # JSON booleans are not user IDs.
        raise ApiError(400, "user_id must be an integer", "user_id")

    target_id = data["user_id"]
    sender_id = g.user.id  # Set by the shared login_required decorator.

    # 422: even a valid ID cannot be used to request yourself.
    if target_id == sender_id:
        raise ApiError(422, "cannot send a friend request to yourself", "user_id")

    # 404: make sure the other user exists before checking for a duplicate.
    if _find_by_id(User, target_id) is None:
        raise ApiError(404, "user not found", "user_id")

    low_id, high_id = sorted((sender_id, target_id))
    pair_query = db.select(Friendship.id).where(
        Friendship.user_low_id == low_id, Friendship.user_high_id == high_id
    )
    # 409: both a pending request and an accepted friendship occupy this pair.
    if db.session.scalar(pair_query) is not None:
        raise ApiError(409, "friendship or request already exists", "user_id")

    friendship = Friendship(
        user_low_id=low_id,
        user_high_id=high_id,
        requested_by=sender_id,
        status="pending",
    )
    db.session.add(friendship)
    try:
        # The database UNIQUE constraint also protects simultaneous requests.
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        # Only a confirmed duplicate is a 409; other DB failures remain errors.
        if db.session.scalar(pair_query) is not None:
            raise ApiError(409, "friendship or request already exists", "user_id")
        raise
    except SQLAlchemyError:
        # A failed write must leave no partly saved relationship behind.
        db.session.rollback()
        raise

    return friendship.to_dict(), 201


def _recipient_id(friendship):
    if friendship.requested_by == friendship.user_low_id:
        return friendship.user_high_id
    return friendship.user_low_id


@bp.patch("/friends/requests/<request_id>")
@login_required
def accept_friend_request(request_id):
    """Allow only the recipient to change a pending request to accepted."""
    request_id = _parse_id(request_id)
    data = request.get_json()

    # 400: malformed bodies, missing fields and wrong types precede 422/404.
    reject_unknown_fields(data, ("action",))
    require_fields(data, ("action",))
    if not isinstance(data["action"], str):
        raise ApiError(400, "action must be a string", "action")

    # Declining uses DELETE on this resource.
    if data["action"] != "accept":
        raise ApiError(422, "action must be accept; use DELETE to decline", "action")

    # 404: look up the resource before revealing any ownership decision.
    friendship = _find_by_id(Friendship, request_id)
    if friendship is None:
        raise ApiError(404, "friend request not found", "id")

    # 403: the shared owner check rejects the sender and unrelated users alike.
    check_owner(_recipient_id(friendship), "only the recipient may accept this request")

    # 409: an already accepted friendship cannot be accepted again.
    if friendship.status != "pending":
        raise ApiError(409, "friend request is not pending", "id")

    try:
        # One conditional UPDATE prevents two accepts from both succeeding.
        result = db.session.execute(
            update(Friendship)
            .where(Friendship.id == request_id, Friendship.status == "pending")
            .values(status="accepted")
        )
        if result.rowcount != 1:
            # A different request changed this row after our earlier read.
            db.session.rollback()
            raise ApiError(409, "friend request is not pending", "id")
        db.session.commit()
    except SQLAlchemyError:
        # Undo the status change if the transaction cannot be committed.
        db.session.rollback()
        raise

    return friendship.to_dict(), 200


@bp.get("/users/<user_id>/friends")
def list_friends(user_id):
    """Public, paginated list of accepted friends; pending requests stay out."""
    user_id = _parse_id(user_id)
    # Shared 400/422 pagination checks run before an unknown-user 404.
    page, size = get_page_args(request)
    if _find_by_id(User, user_id) is None:
        raise ApiError(404, "user not found", "id")

    # Select the other user in either direction, once per accepted pair.
    query = (
        db.select(User)
        .join(
            Friendship,
            or_(
                and_(
                    Friendship.user_low_id == user_id,
                    User.id == Friendship.user_high_id,
                ),
                and_(
                    Friendship.user_high_id == user_id,
                    User.id == Friendship.user_low_id,
                ),
            ),
        )
        .where(Friendship.status == "accepted")
        .order_by(User.id)  # Stable order avoids duplicates across page boundaries.
    )
    # A valid page far beyond the data is empty, even if its offset would
    # overflow SQLite's INTEGER range. Keep its real total and requested page.
    if (page - 1) * size > SQLITE_INT_MAX:
        total = db.session.scalar(
            db.select(db.func.count()).select_from(query.order_by(None).subquery())
        )
        return {"items": [], "page": page, "size": size, "total": total}, 200

    # Publish only the two fields agreed for friend lists, not private profiles.
    return paginate_query(
        request, query, lambda user: {"id": user.id, "username": user.username}
    ), 200

def _delete_friendship(criteria, missing):
    """Delete only a row that still meets the route's state and ownership checks."""
    try:
        result = db.session.execute(delete(Friendship).where(*criteria))
        if result.rowcount != 1:
            db.session.rollback()
            raise missing
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise
    return "", 204


@bp.delete("/friends/requests/<request_id>")
@login_required
def decline_friend_request(request_id):
    friendship = _find_by_id(Friendship, _parse_id(request_id))
    if friendship is None:
        raise ApiError(404, "friend request not found", "id")
    check_owner(_recipient_id(friendship), "only the recipient may decline this request")
    conflict = ApiError(409, "friend request is not pending", "id")
    if friendship.status != "pending":
        raise conflict
    return _delete_friendship((
        Friendship.id == friendship.id,
        Friendship.user_low_id == friendship.user_low_id,
        Friendship.user_high_id == friendship.user_high_id,
        Friendship.requested_by == friendship.requested_by,
        Friendship.status == "pending",
    ), conflict)


@bp.delete("/friends/<user_id>")
@login_required
def remove_friend(user_id):
    user_id = _parse_id(user_id)
    if user_id == g.user.id:
        raise ApiError(422, "cannot remove yourself as a friend", "user_id")
    if _find_by_id(User, user_id) is None:
        raise ApiError(404, "user not found", "user_id")
    low, high = sorted((g.user.id, user_id))
    return _delete_friendship((
        Friendship.user_low_id == low,
        Friendship.user_high_id == high,
        Friendship.status == "accepted",
    ), ApiError(404, "friendship not found", "user_id"))
