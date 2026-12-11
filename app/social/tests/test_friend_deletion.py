import pytest

from app.auth import create_token
from app.extensions import db
from app.social.models import Friendship
from app.users.models import User


@pytest.mark.parametrize("operation,actor,sender,state,target,code,message,field", [
    ("decline", None, 7, "pending", "row", 401, "authentication required", None),
    ("decline", 7, 7, "pending", "row", 403, "only the recipient may decline this request", None),
    ("decline", 6, 7, "pending", "row", 403, "only the recipient may decline this request", None),
    ("decline", 2, 7, "accepted", "row", 409, "friend request is not pending", "id"),
    ("decline", 2, 7, "pending", "9999", 404, "friend request not found", "id"),
    ("decline", 2, 7, "pending", "bad", 400, "id must be an integer", "id"),
    ("decline", 2, 7, "pending", "row", 204, None, None),
    ("decline", 7, 2, "pending", "row", 204, None, None),
    ("remove", None, 7, "accepted", "2", 401, "authentication required", None),
    ("remove", 7, 7, "accepted", "7", 422, "cannot remove yourself as a friend", "user_id"),
    ("remove", 7, 7, "accepted", "9999", 404, "user not found", "user_id"),
    ("remove", 7, 7, "pending", "2", 404, "friendship not found", "user_id"),
    ("remove", 6, 7, "accepted", "2", 404, "friendship not found", "user_id"),
    ("remove", 7, 7, "accepted", "2", 204, None, None),
    ("remove", 2, 7, "accepted", "7", 204, None, None),
])
def test_friend_deletion(client, friendship, friendship_snapshot, operation,
                         actor, sender, state, target, code, message, field):
    row_id = friendship(requested_by=sender, status=state).id
    other_id = friendship(low=2, high=8, requested_by=8).id
    before = friendship_snapshot()
    headers = {}
    if actor is not None:
        token = create_token(db.session.get(User, actor))
        headers["Authorization"] = f"Bearer {token}"
    if operation == "decline":
        path = f"/friends/requests/{row_id if target == 'row' else target}"
    else:
        path = f"/friends/{target}"
    response = client.delete(path, headers=headers)
    assert response.status_code == code
    if code == 204:
        assert response.data == b""
        assert db.session.get(Friendship, row_id) is None
        assert db.session.get(Friendship, other_id) is not None
        assert client.delete(path, headers=headers).status_code == 404
    else:
        assert response.get_json() == {"error": {"code": code, "message": message, "field": field}}
        assert friendship_snapshot() == before
