"""Unmodified production authentication integration gate.

These tests intentionally DO NOT use request_as, xfail or skip. They expose the
current shared-auth blocker: login_required in the supplied source assigns user
1 without checking a Bearer token. Run this file separately from the isolated
social tests; it must pass after the shared auth implementation is merged.

"""

import pytest

from app.auth import create_token
from app.extensions import db
from app.users.models import User


@pytest.mark.parametrize("operation", ["send", "accept"])
def test_protected_social_write_requires_authentication(
    client, friendship, friendship_snapshot, operation
):
    if operation == "send":
        method, path, payload = "POST", "/friends/requests", {"user_id": 2}
    else:
        row = friendship()
        method, path, payload = "PATCH", f"/friends/requests/{row.id}", {"action": "accept"}
    before = friendship_snapshot()
    response = client.open(path, method=method, json=payload)
    assert response.status_code == 401
    assert response.get_json() == {
        "error": {"code": 401, "message": "authentication required", "field": None}
    }
    assert friendship_snapshot() == before


def test_invalid_bearer_token_is_rejected(client, friendship_snapshot):
    response = client.post(
        "/friends/requests",
        json={"user_id": 2},
        headers={"Authorization": "Bearer not-a-valid-token"},
    )
    assert response.status_code == 401
    assert friendship_snapshot() == []


def test_real_token_determines_sender_instead_of_placeholder_user(client):
    token = create_token(db.session.get(User, 7))
    response = client.post(
        "/friends/requests",
        json={"user_id": 2},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    body = response.get_json()
    assert (body["user_low_id"], body["user_high_id"], body["requested_by"]) == (2, 7, 7)
