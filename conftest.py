"""Shared pytest fixtures: the app with the real seed data in an in-memory database.

The forum and review tests use these, so their ids match seed.py and the Bruno examples
(game 3 = Hades, thread 12, posts 40 and 41, reviews 12 and 15, ...).
Each test gets a fresh database, so tests can change data without affecting each other.

Run every test from the project folder:  python -m pytest
"""

import pytest
from werkzeug.security import generate_password_hash

import seed as seed_module
from app import create_app
from app.extensions import db

# Hashing a password is slow on purpose (scrypt). seed.py hashes it once per user;
# working it out once here and reusing it keeps each test fast. Logins still check it for real.
SEED_PASSWORD_HASH = generate_password_hash(seed_module.PASSWORD)

EMAILS = {user_id: email for user_id, _, email, _, _ in seed_module.USERS}


@pytest.fixture
def seeded_app(monkeypatch):
    monkeypatch.setattr(seed_module, "generate_password_hash", lambda password: SEED_PASSWORD_HASH)
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-only-secret-key-with-at-least-32-bytes",
        "SQLALCHEMY_DATABASE_URI": "sqlite://",  # in memory: never touches instance/games.db
    })
    with app.app_context():
        db.create_all()
        seed_module.seed()
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(seeded_app):
    return seeded_app.test_client()


@pytest.fixture
def login(client):
    """login(7) -> headers with a real token for seeded user 7, from POST /auth/login."""
    def headers_for(user_id):
        response = client.post("/auth/login", json={
            "email": EMAILS[user_id], "password": seed_module.PASSWORD,
        })
        assert response.status_code == 200
        return {"Authorization": f"Bearer {response.get_json()['access_token']}"}
    return headers_for
