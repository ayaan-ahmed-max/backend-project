"""Friendship endpoint behaviour with test identities, not real JWT auth.

See test_social_auth_integration.py for the separate production-auth gate.

"""

from datetime import datetime, timedelta
import sqlite3

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.social.models import Friendship


def assert_error(response, code, message, field=None):
    assert response.status_code == code
    assert response.get_json() == {
        "error": {"code": code, "message": message, "field": field}
    }


def assert_friendship_body(body, *, low, high, requested_by, status):
    assert set(body) == {
        "id", "user_low_id", "user_high_id", "requested_by", "status", "created_at"
    }
    assert isinstance(body["id"], int)
    assert body["user_low_id"] == low
    assert body["user_high_id"] == high
    assert body["requested_by"] == requested_by
    assert body["status"] == status
    assert body["created_at"].endswith("Z")
    timestamp = datetime.fromisoformat(body["created_at"].replace("Z", "+00:00"))
    assert timestamp.utcoffset() == timedelta(0)


@pytest.mark.parametrize("sender,recipient", [(7, 2), (2, 7)])
def test_send_stores_one_canonical_pending_pair(request_as, sender, recipient):
    response = request_as(sender, "POST", "/friends/requests", json={"user_id": recipient})

    assert response.status_code == 201
    body = response.get_json()
    assert_friendship_body(body, low=2, high=7, requested_by=sender, status="pending")
    rows = db.session.scalars(db.select(Friendship)).all()
    assert len(rows) == 1
    assert rows[0].id == body["id"]
    assert rows[0].requested_by == sender


@pytest.mark.parametrize(
    "payload,code,message,field",
    [
        ({}, 400, "user_id is required", "user_id"),
        ({"user_id": 2, "note": "hi"}, 400, "unknown field: note", "note"),
        ({"note": "hi"}, 400, "unknown field: note", "note"),
        ({"user_id": 7}, 422, "cannot send a friend request to yourself", "user_id"),
        ({"user_id": 99999}, 404, "user not found", "user_id"),
        ({"user_id": 0}, 404, "user not found", "user_id"),
        ({"user_id": -1}, 404, "user not found", "user_id"),
        ({"user_id": 2**63}, 404, "user not found", "user_id"),
        ({"user_id": -(2**63) - 1}, 404, "user not found", "user_id"),
    ],
)
def test_rejected_send_does_not_write(
    request_as, friendship_snapshot, payload, code, message, field
):
    before = friendship_snapshot()
    response = request_as(7, "POST", "/friends/requests", json=payload)
    assert_error(response, code, message, field)
    assert friendship_snapshot() == before


@pytest.mark.parametrize("value", [True, False, 2.0, "2", None, [], {}])
def test_send_requires_json_integer_not_boolean(request_as, friendship_snapshot, value):
    response = request_as(7, "POST", "/friends/requests", json={"user_id": value})
    assert_error(response, 400, "user_id must be an integer", "user_id")
    assert friendship_snapshot() == []


@pytest.mark.parametrize("method,path", [("POST", "/friends/requests"), ("PATCH", "/friends/requests/1")])
@pytest.mark.parametrize("raw_json", ["null", "[]", '"hello"', "1", "true"])
def test_write_body_must_be_json_object(request_as, friendship_snapshot, method, path, raw_json):
    response = request_as(7, method, path, data=raw_json, content_type="application/json")
    assert_error(response, 400, "request body must be a JSON object")
    assert friendship_snapshot() == []


@pytest.mark.parametrize("method,path", [("POST", "/friends/requests"), ("PATCH", "/friends/requests/1")])
@pytest.mark.parametrize("data,content_type", [('{"broken":', "application/json"), ("", "application/json"), ('{"user_id":2}', "text/plain")])
def test_malformed_json_uses_shared_error_contract(
    request_as, friendship_snapshot, method, path, data, content_type
):
    response = request_as(7, method, path, data=data, content_type=content_type)
    assert_error(response, 400, "request body must be valid JSON")
    assert friendship_snapshot() == []


@pytest.mark.parametrize("status", ["pending", "accepted"])
@pytest.mark.parametrize("sender,recipient", [(7, 2), (2, 7)])
def test_same_and_reverse_pair_are_conflicts(
    request_as, friendship, friendship_snapshot, status, sender, recipient
):
    friendship(status=status)
    before = friendship_snapshot()
    response = request_as(sender, "POST", "/friends/requests", json={"user_id": recipient})
    assert_error(response, 409, "friendship or request already exists", "user_id")
    assert friendship_snapshot() == before


@pytest.mark.parametrize("sender,recipient", [(7, 2), (2, 7)])
def test_recipient_accepts_existing_row_and_keeps_timestamp(
    request_as, friendship, sender, recipient
):
    row = friendship(requested_by=sender)
    row_id, created_at = row.id, row.created_at
    response = request_as(recipient, "PATCH", f"/friends/requests/{row_id}", json={"action": "accept"})

    assert response.status_code == 200
    body = response.get_json()
    assert_friendship_body(body, low=2, high=7, requested_by=sender, status="accepted")
    assert body["id"] == row_id
    assert len(db.session.scalars(db.select(Friendship)).all()) == 1
    db.session.expire_all()
    stored = db.session.get(Friendship, row_id)
    assert stored.status == "accepted"
    assert stored.created_at == created_at


@pytest.mark.parametrize("actor", [7, 6, 1])
def test_sender_outsider_and_maintainer_cannot_accept(
    request_as, friendship, friendship_snapshot, actor
):
    row = friendship()
    before = friendship_snapshot()
    response = request_as(actor, "PATCH", f"/friends/requests/{row.id}", json={"action": "accept"})
    assert_error(response, 403, "only the recipient may accept this request")
    assert friendship_snapshot() == before


@pytest.mark.parametrize(
    "payload,code,message,field",
    [
        ({}, 400, "action is required", "action"),
        ({"action": "accept", "status": "accepted"}, 400, "unknown field: status", "status"),
        ({"action": "decline"}, 422, "action must be accept; use DELETE to decline", "action"),
        ({"action": "Accept"}, 422, "action must be accept; use DELETE to decline", "action"),
        ({"action": ""}, 422, "action must be accept; use DELETE to decline", "action"),
    ],
)
def test_bad_accept_payload_precedes_missing_request_lookup(
    request_as, friendship_snapshot, payload, code, message, field
):
    response = request_as(2, "PATCH", "/friends/requests/99999", json=payload)
    assert_error(response, code, message, field)
    assert friendship_snapshot() == []


@pytest.mark.parametrize("value", [True, 1, None, [], {}])
def test_accept_action_must_be_string(request_as, friendship_snapshot, value):
    response = request_as(2, "PATCH", "/friends/requests/99999", json={"action": value})
    assert_error(response, 400, "action must be a string", "action")
    assert friendship_snapshot() == []


@pytest.mark.parametrize("request_id", [99999, 0, -1, 2**63, -(2**63) - 1])
def test_accept_unknown_request(request_as, request_id):
    response = request_as(2, "PATCH", f"/friends/requests/{request_id}", json={"action": "accept"})
    assert_error(response, 404, "friend request not found", "id")


def test_repeat_accept_is_conflict_and_keeps_row(request_as, friendship, friendship_snapshot):
    row = friendship(status="accepted")
    before = friendship_snapshot()
    response = request_as(2, "PATCH", f"/friends/requests/{row.id}", json={"action": "accept"})
    assert_error(response, 409, "friend request is not pending", "id")
    assert friendship_snapshot() == before


def test_ownership_precedes_status_conflict(request_as, friendship, friendship_snapshot):
    row = friendship(status="accepted")
    before = friendship_snapshot()
    response = request_as(7, "PATCH", f"/friends/requests/{row.id}", json={"action": "accept"})
    assert_error(response, 403, "only the recipient may accept this request")
    assert friendship_snapshot() == before


@pytest.mark.parametrize("path_id", ["abc", "2.5", "true"])
def test_nonnumeric_request_id_is_400_not_router_404(request_as, path_id):
    response = request_as(2, "PATCH", f"/friends/requests/{path_id}", json={"action": "accept"})
    assert_error(response, 400, "id must be an integer", "id")


def test_public_list_includes_both_sides_excludes_pending_and_private_fields(client, friendship):
    # Insert in a different order from user IDs so pagination must have ORDER BY.
    friendship(low=7, high=8, requested_by=8, status="accepted")
    friendship(low=2, high=7, requested_by=7, status="accepted")
    friendship(low=6, high=7, requested_by=6, status="pending")
    friendship(low=1, high=6, requested_by=1, status="accepted")

    response = client.get("/users/7/friends")  # No Bearer token: this list is public.
    assert response.status_code == 200
    assert response.get_json() == {
        "items": [{"id": 2, "username": "mira_plays"}, {"id": 8, "username": "another_player"}],
        "page": 1,
        "size": 20,
        "total": 2,
    }
    # Exact item equality above excludes email, password_hash, bio and role.
    other_side = client.get("/users/2/friends")
    assert other_side.get_json()["items"] == [{"id": 7, "username": "pixelknight"}]


@pytest.mark.parametrize("page,expected_ids", [(1, [2, 6]), (2, [8]), (3, [])])
def test_list_pagination_has_stable_order_and_full_total(client, friendship, page, expected_ids):
    friendship(low=7, high=8, requested_by=7, status="accepted")
    friendship(low=6, high=7, requested_by=6, status="accepted")
    friendship(low=2, high=7, requested_by=2, status="accepted")

    response = client.get(f"/users/7/friends?page={page}&size=2")
    assert response.status_code == 200
    body = response.get_json()
    assert [item["id"] for item in body["items"]] == expected_ids
    assert {key: body[key] for key in ("page", "size", "total")} == {"page": page, "size": 2, "total": 3}


def test_empty_public_list_and_maximum_page_size(client):
    response = client.get("/users/7/friends?size=100")
    assert response.status_code == 200
    assert response.get_json() == {"items": [], "page": 1, "size": 100, "total": 0}


def test_extremely_large_page_is_empty_with_real_total(client, friendship):
    friendship(status="accepted")
    friendship(low=7, high=8, requested_by=8, status="accepted")
    page = 10**30
    response = client.get(f"/users/7/friends?page={page}&size=20")
    assert response.status_code == 200
    assert response.get_json() == {"items": [], "page": page, "size": 20, "total": 2}


@pytest.mark.parametrize(
    "query,code,message,field",
    [
        ("page=abc", 400, "page must be an integer", "page"),
        ("size=abc", 400, "size must be an integer", "size"),
        ("page=0", 422, "page must be 1 or more", "page"),
        ("page=-1", 422, "page must be 1 or more", "page"),
        ("size=0", 422, "size must be between 1 and 100", "size"),
        ("size=101", 422, "size must be between 1 and 100", "size"),
        ("page=0&size=abc", 400, "size must be an integer", "size"),
    ],
)
def test_pagination_validation_precedes_unknown_user(client, query, code, message, field):
    response = client.get(f"/users/99999/friends?{query}")
    assert_error(response, code, message, field)


@pytest.mark.parametrize("user_id", [99999, 0, -1, 2**63, -(2**63) - 1])
def test_list_unknown_user_is_404(client, user_id):
    response = client.get(f"/users/{user_id}/friends")
    assert_error(response, 404, "user not found", "id")


@pytest.mark.parametrize("path_id", ["abc", "2.5", "true"])
def test_nonnumeric_user_id_is_400_not_router_404(client, path_id):
    response = client.get(f"/users/{path_id}/friends")
    assert_error(response, 400, "id must be an integer", "id")


@pytest.mark.parametrize("operation", ["send", "accept"])
def test_database_failure_rolls_back_changes_and_next_write_works(
    request_as, friendship, friendship_snapshot, monkeypatch, operation
):
    if operation == "send":
        actor, method, path, payload = 7, "POST", "/friends/requests", {"user_id": 2}
    else:
        row = friendship()
        actor, method, path, payload = 2, "PATCH", f"/friends/requests/{row.id}", {"action": "accept"}
    before = friendship_snapshot()

    def fail_after_flush():
        # The INSERT/UPDATE reaches SQLite. A real rollback must undo it.
        db.session.flush()
        raise IntegrityError("injected commit failure", {}, sqlite3.IntegrityError("test failure"))

    with monkeypatch.context() as patch:
        patch.setattr(db.session, "commit", fail_after_flush)
        response = request_as(actor, method, path, json=payload)

    assert_error(response, 500, "internal server error")
    assert db.session.is_active
    assert friendship_snapshot() == before
    retry = request_as(actor, method, path, json=payload)
    assert retry.status_code == (201 if operation == "send" else 200)
