"""Profile tests: GET and PATCH /users/{id} (Ayaan, Task 1).

Seed used here: user 7 = pixelknight, user 2 = mira_plays, user 1 = mod_alex (maintainer).
"""

import pytest

from app.extensions import db
from app.users.models import User

PIXEL = {
    "id": 7,
    "username": "pixelknight",
    "role": "player",
    "bio": "RPG fan and trophy hunter",
    "created_at": "2026-11-17T10:30:00Z",
}


def assert_error(response, code, message, field=None):
    assert response.status_code == code, response.get_json()
    assert response.get_json() == {"error": {"code": code, "message": message, "field": field}}


def all_profiles():
    """Every user straight from the database, to prove a refused request changed nothing."""
    db.session.expire_all()  # forget cached copies, so this really reads the database
    return [(u.id, u.username, u.role, u.bio) for u in db.session.scalars(db.select(User).order_by(User.id))]


# ---------------------------------------------------------------- GET /users/{id}

def test_anyone_can_view_a_profile(client):
    response = client.get("/users/7")  # no token

    assert response.status_code == 200
    assert response.get_json() == PIXEL  # exact match, so email and password_hash can't leak


@pytest.mark.parametrize("user_id, code, message", [
    ("abc", 400, "id must be an integer"),
    ("99999", 404, "user not found"),
    ("9" * 30, 404, "user not found"),  # too big for SQLite: must not be a 500
])
def test_view_profile_sad_paths(client, user_id, code, message):
    assert_error(client.get(f"/users/{user_id}"), code, message, "id")


# -------------------------------------------------------------- PATCH /users/{id}

def test_owner_changes_username_and_bio(client, login):
    body = {"username": "pixelknight_91", "bio": "Mostly RPGs and roguelikes"}
    response = client.patch("/users/7", json=body, headers=login(7))

    assert response.status_code == 200
    assert response.get_json() == {**PIXEL, **body}
    assert client.get("/users/7").get_json() == {**PIXEL, **body}  # it was saved, not just echoed


@pytest.mark.parametrize("body, expected", [
    ({"bio": "New bio"}, {"bio": "New bio"}),  # username untouched
    ({"username": "  spaced  "}, {"username": "spaced"}),  # trimmed, bio untouched
    ({"username": "pixelknight"}, {}),  # your own current name is not a clash
    ({"bio": None}, {"bio": None}),
    ({"bio": "   "}, {"bio": None}),
    ({"bio": "x" * 500}, {"bio": "x" * 500}),  # exactly at the limit
])
def test_patch_changes_only_what_was_sent(client, login, body, expected):
    response = client.patch("/users/7", json=body, headers=login(7))

    assert response.status_code == 200
    assert response.get_json() == {**PIXEL, **expected}


@pytest.mark.parametrize("user_id, body, code, message, field", [
    (7, {}, 400, "username or bio is required", None),
    (7, {"email": "new@example.com"}, 400, "unknown field: email", "email"),
    (7, {"username": 5}, 400, "username must be a string", "username"),
    (7, {"username": None}, 400, "username must be a string", "username"),
    (7, {"bio": 5}, 400, "bio must be a string or null", "bio"),
    (7, {"username": "   "}, 422, "username must be between 1 and 30 characters", "username"),
    (7, {"username": "x" * 31}, 422, "username must be between 1 and 30 characters", "username"),
    (7, {"bio": "x" * 501}, 422, "bio must be 500 characters or fewer", "bio"),
    (7, {"bio": "ok", "username": ""}, 422, "username must be between 1 and 30 characters", "username"),
    ("abc", {"bio": "Hello"}, 400, "id must be an integer", "id"),
    (99999, {"bio": "Hello"}, 404, "user not found", "id"),
    (2, {"bio": "Edited by someone else"}, 403, "you can only edit your own profile", None),
    (7, {"role": "maintainer"}, 403, "role cannot be changed through the API", "role"),
    (7, {"bio": "ok", "role": "maintainer"}, 403, "role cannot be changed through the API", "role"),
    (7, {"username": "mira_plays"}, 409, "username is already taken", "username"),
])
def test_patch_sad_paths_change_nothing(client, login, user_id, body, code, message, field):
    headers = login(7)
    before = all_profiles()

    assert_error(client.patch(f"/users/{user_id}", json=body, headers=headers), code, message, field)
    assert all_profiles() == before


def test_patch_without_a_token_is_401(client):
    before = all_profiles()
    assert_error(client.patch("/users/7", json={"bio": "Hello"}), 401, "authentication required")
    assert all_profiles() == before


def test_a_maintainer_cannot_edit_someone_elses_profile(client, login):
    response = client.patch("/users/7", json={"bio": "Hello"}, headers=login(1))
    assert_error(response, 403, "you can only edit your own profile")


def test_username_taken_between_the_check_and_the_save_is_409(client, login, monkeypatch):
    # hide the clash from our own check, so only the database's UNIQUE rule can catch it
    headers = login(7)
    real_scalar = db.session.scalar
    monkeypatch.setattr(db.session, "scalar", lambda *args, **kwargs: None)
    response = client.patch("/users/7", json={"username": "mira_plays"}, headers=headers)
    monkeypatch.setattr(db.session, "scalar", real_scalar)

    assert_error(response, 409, "username is already taken", "username")
    assert client.get("/users/7").get_json() == PIXEL
