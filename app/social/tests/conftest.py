"""Isolated database fixtures for the Task 6 friendship MVP.

Only ``request_as`` substitutes authentication, and only in the temporary Flask
application used by that test.  Tests without that fixture use production auth.

"""

from functools import wraps

import pytest
from flask import g, request
from sqlalchemy import text
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.social.models import Friendship
from app.users.models import User


TEST_PASSWORD = "Task6-example-password"


@pytest.fixture
def app():
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "task6-test-only-secret-with-at-least-32-bytes",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
        }
    )
    with app.app_context():
        db.create_all()
        password_hash = generate_password_hash(TEST_PASSWORD)
        db.session.add_all(
            [
                User(
                    id=user_id,
                    username=username,
                    email=f"player{user_id}@example.test",
                    password_hash=password_hash,
                    role=role,
                    bio="Not part of a public friends-list item",
                )
                for user_id, username, role in (
                    (1, "maintainer", "maintainer"),
                    (2, "mira_plays", "player"),
                    (6, "third_player", "player"),
                    (7, "pixelknight", "player"),
                    (8, "another_player", "player"),
                )
            ]
        )
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """A normal client: production login_required is left intact."""
    return app.test_client()


@pytest.fixture
def request_as(app, monkeypatch):
    """Exercise real social views with an explicitly chosen test identity.

    The supplied app's login_required is a placeholder that always sets user 1.
    Unwrap only the two social write views in this test app so the route's
    authorisation, validation, errors and database behaviour can be tested for
    different users.  This fixture does NOT test Bearer/JWT authentication.
    The X-Test-User header exists only inside this fixture, never in the app.
    """

    def test_auth_for(view):
        assert hasattr(view, "__wrapped__"), "Social writes must use login_required"
        route = view.__wrapped__

        @wraps(route)
        def test_authenticated_view(*args, **kwargs):
            actor_id = request.headers.get("X-Test-User")
            assert actor_id is not None, "Use request_as for isolated write tests"
            g.user = db.session.get(User, int(actor_id))
            assert g.user is not None, "Test actor must exist in the fixture"
            return route(*args, **kwargs)

        return test_authenticated_view

    for endpoint in ("social.send_friend_request", "social.accept_friend_request"):
        monkeypatch.setitem(
            app.view_functions, endpoint, test_auth_for(app.view_functions[endpoint])
        )

    client = app.test_client()

    def call(actor_id, method, path, **kwargs):
        headers = dict(kwargs.pop("headers", {}))
        headers["X-Test-User"] = str(actor_id)
        return client.open(path, method=method, headers=headers, **kwargs)

    return call


@pytest.fixture
def friendship(app):
    def create(low=2, high=7, requested_by=7, status="pending"):
        row = Friendship(
            user_low_id=low,
            user_high_id=high,
            requested_by=requested_by,
            status=status,
        )
        db.session.add(row)
        db.session.commit()
        return row

    return create


@pytest.fixture
def friendship_snapshot(app):
    """Read every persisted field so rejected writes cannot silently alter rows."""
    def snapshot():
        rows = db.session.execute(
            text(
                "SELECT id, user_low_id, user_high_id, requested_by, status, "
                "created_at FROM friendships ORDER BY id"
            )
        ).all()
        return [tuple(row) for row in rows]

    return snapshot
