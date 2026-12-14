"""Register, login and token tests (Ayaan, Task 1).
Uses the real seed data from the root conftest.py; codes and messages follow
design_docs/ayaan_d2_rows.md and the shared error contract.

Seed used here: user 7 = pixelknight (pixel@example.com), user 1 = mod_alex (maintainer).
Every seeded account uses the password correct-horse-42.
"""

from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.extensions import db
from app.users.models import User

PASSWORD = "correct-horse-42"
NEW_PLAYER = {"username": "new_player", "email": "new@example.com", "password": PASSWORD}


def assert_error(response, code, message, field=None):
    """The team's shared error body: {"error": {"code", "message", "field"}}."""
    assert response.status_code == code, response.get_json()
    assert response.get_json() == {"error": {"code": code, "message": message, "field": field}}


def user_count():
    return db.session.scalar(db.select(db.func.count()).select_from(User))


def register(client, **changes):
    """POST /auth/register with NEW_PLAYER, plus any fields changed for this test."""
    body = {**NEW_PLAYER, **changes}
    return client.post("/auth/register", json={k: v for k, v in body.items() if v is not None})


# ------------------------------------------------------------ POST /auth/register

def test_register_creates_a_player(client):
    response = register(client)

    assert response.status_code == 201
    body = response.get_json()
    assert body["username"] == "new_player"
    assert body["role"] == "player"  # the database default, never chosen by the client
    assert "email" not in body and "password_hash" not in body


def test_register_stores_a_hash_not_the_password(client):
    register(client)

    user = db.session.scalar(db.select(User).filter_by(username="new_player"))
    assert user.password_hash != PASSWORD
    assert user.password_hash.startswith("scrypt:")


def test_register_cleans_the_username_and_email(client):
    response = register(client, username="  spaced  ", email="MiXeD@Example.COM")

    assert response.get_json()["username"] == "spaced"
    user = db.session.scalar(db.select(User).filter_by(username="spaced"))
    assert user.email == "mixed@example.com"


@pytest.mark.parametrize("changes, code, message, field", [
    ({"password": None}, 400, "password is required", "password"),
    ({"role": "maintainer"}, 400, "unknown field: role", "role"),
    ({"username": 5}, 400, "username must be a string", "username"),
    ({"username": "   "}, 422, "username must be between 1 and 30 characters", "username"),
    ({"username": "x" * 31}, 422, "username must be between 1 and 30 characters", "username"),
    ({"email": "not-an-email"}, 422, "email is not a valid email address", "email"),
    ({"password": "seven77"}, 422, "password must be at least 8 characters", "password"),
    ({"email": "PIXEL@example.com"}, 409, "email is already registered", "email"),
    ({"username": "pixelknight"}, 409, "username is already taken", "username"),
])
def test_register_sad_paths_change_nothing(client, changes, code, message, field):
    before = user_count()

    assert_error(register(client, **changes), code, message, field)
    assert user_count() == before


def test_register_with_no_json_is_400_not_415(client):
    # Flask's own 415 is turned into our 400, so every unreadable body fails the same way
    assert_error(client.post("/auth/register"), 400, "request body must be valid JSON")


def test_register_with_a_list_body_is_400(client):
    assert_error(client.post("/auth/register", json=["new_player"]), 400, "request body must be a JSON object")


# --------------------------------------------------------------- POST /auth/login

def test_login_returns_a_token(client):
    response = client.post("/auth/login", json={"email": "pixel@example.com", "password": PASSWORD})

    assert response.status_code == 200
    body = response.get_json()
    assert body["token_type"] == "Bearer"
    assert body["expires_in"] == 3600
    assert body["user_id"] == 7
    assert isinstance(body["access_token"], str)


def test_login_email_is_not_case_sensitive(client):
    response = client.post("/auth/login", json={"email": "  PIXEL@Example.com ", "password": PASSWORD})

    assert response.status_code == 200
    assert response.get_json()["user_id"] == 7


@pytest.mark.parametrize("email, password", [
    ("pixel@example.com", "wrong-password-99"),  # right email, wrong password
    ("nobody@example.com", PASSWORD),  # unknown email
])
def test_login_failures_give_the_same_401(client, email, password):
    # the same message for both, so login can't be used to find out which emails exist
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert_error(response, 401, "incorrect email or password")


@pytest.mark.parametrize("body, code, message, field", [
    ({"password": PASSWORD}, 400, "email is required", "email"),
    ({"email": "pixel@example.com", "password": PASSWORD, "remember": True}, 400, "unknown field: remember", "remember"),
    ({"email": "pixel@example.com", "password": 42}, 400, "password must be a string", "password"),
])
def test_login_bad_bodies_are_400(client, body, code, message, field):
    assert_error(client.post("/auth/login", json=body), code, message, field)


# ------------------------------------------- login_required and maintainer_required

THREAD = {"title": "Token test", "body": "Checking the shared login check."}


def make_token(app, user_id, expires_in):
    claims = {"sub": str(user_id), "exp": datetime.now(timezone.utc) + expires_in}
    return jwt.encode(claims, app.config["SECRET_KEY"], algorithm="HS256")


def test_a_real_token_is_accepted(client, login):
    response = client.post("/games/3/threads", json=THREAD, headers=login(7))
    assert response.status_code == 201


@pytest.mark.parametrize("header, message", [
    (None, "authentication required"),  # no header at all
    ("Token abc", "authentication required"),  # wrong word before the token
    ("Bearer", "authentication required"),  # nothing after Bearer
    ("Bearer not-a-real-token", "invalid token"),
])
def test_missing_or_broken_tokens_are_401(client, header, message):
    headers = {"Authorization": header} if header else {}
    response = client.post("/games/3/threads", json=THREAD, headers=headers)
    assert_error(response, 401, message)


def test_an_expired_token_is_401(client, seeded_app):
    token = make_token(seeded_app, 7, timedelta(seconds=-1))
    response = client.post("/games/3/threads", json=THREAD, headers={"Authorization": f"Bearer {token}"})
    assert_error(response, 401, "token has expired")


def test_a_token_signed_with_another_key_is_401(client):
    claims = {"sub": "7", "exp": datetime.now(timezone.utc) + timedelta(hours=1)}
    token = jwt.encode(claims, "someone-elses-secret-key-of-32-bytes", algorithm="HS256")
    response = client.post("/games/3/threads", json=THREAD, headers={"Authorization": f"Bearer {token}"})
    assert_error(response, 401, "invalid token")


def test_a_token_for_a_missing_user_is_401(client, seeded_app):
    token = make_token(seeded_app, 999, timedelta(hours=1))
    response = client.post("/games/3/threads", json=THREAD, headers={"Authorization": f"Bearer {token}"})
    assert_error(response, 401, "invalid token")


def test_a_player_on_a_maintainer_route_is_403(client, login):
    response = client.post("/games", json={"title": "Not allowed"}, headers=login(7))
    assert_error(response, 403, "maintainer access required")
