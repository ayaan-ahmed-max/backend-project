"""Collection endpoint cases from the D2 inventory."""

import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.catalogue.models import Game
from app.collection.models import CollectionEntry
from app.extensions import db
from app.users.models import User


TEST_PASSWORD = "collection-example-password"


@pytest.fixture
def app():
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "collection-test-only-secret-over-32-bytes",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
        }
    )
    with application.app_context():
        db.create_all()
        password_hash = generate_password_hash(TEST_PASSWORD)
        db.session.add_all(
            [
                User(
                    id=user_id,
                    username=f"player{user_id}",
                    email=f"player{user_id}@example.test",
                    password_hash=password_hash,
                )
                for user_id in (2, 7)
            ]
        )
        db.session.add_all([Game(id=3, title="Game three"), Game(id=5, title="Game five")])
        db.session.commit()

    yield application

    with application.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def player_7_headers(client):
    response = client.post(
        "/auth/login",
        json={"email": "player7@example.test", "password": TEST_PASSWORD},
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["user_id"] == 7
    return {"Authorization": f"Bearer {body['access_token']}"}


def collection_snapshot(app):
    """Read each persisted field to detect any changes after rejected writes."""
    with app.app_context():
        query = db.select(
            CollectionEntry.id,
            CollectionEntry.user_id,
            CollectionEntry.game_id,
            CollectionEntry.status,
            CollectionEntry.added_at,
            CollectionEntry.updated_at,
        ).order_by(CollectionEntry.id)
        return db.session.execute(query).all()


@pytest.fixture
def existing_entries(app):
    with app.app_context():
        db.session.add_all(
            [
                CollectionEntry(user_id=7, game_id=3, status="played"),
                CollectionEntry(user_id=2, game_id=3, status="owned"),
            ]
        )
        db.session.commit()
    return collection_snapshot(app)


def assert_error(response, status, message, field=None):
    assert response.status_code == status
    assert response.get_json() == {
        "error": {"code": status, "message": message, "field": field}
    }


def test_put_creates_changes_and_repeats_without_a_second_row(app, client, player_7_headers):
    path = "/users/7/collection/3"
    assert collection_snapshot(app) == []

    created = client.put(path, headers=player_7_headers, json={"status": "wanted"})
    assert created.status_code == 201
    assert created.get_json() == {"user_id": 7, "game_id": 3, "status": "wanted"}
    created_row, = collection_snapshot(app)
    assert (created_row.user_id, created_row.game_id, created_row.status) == (7, 3, "wanted")

    changed = client.put(path, headers=player_7_headers, json={"status": "played"})
    assert changed.status_code == 200
    assert changed.get_json() == {"user_id": 7, "game_id": 3, "status": "played"}
    changed_row, = collection_snapshot(app)
    assert changed_row.id == created_row.id
    assert (changed_row.user_id, changed_row.game_id, changed_row.status) == (7, 3, "played")
    assert changed_row.added_at == created_row.added_at
    assert changed_row.updated_at > created_row.updated_at

    repeated = client.put(path, headers=player_7_headers, json={"status": "played"})
    assert repeated.status_code == 200
    assert repeated.get_json() == changed.get_json()
    assert collection_snapshot(app) == [changed_row]


@pytest.mark.parametrize(
    ("path", "payload", "signed_in", "status", "message", "field"),
    [
        ("/users/7/collection/3", {"status": "wanted"}, False, 401, "authentication required", None),
        ("/users/7/collection/3", {}, True, 400, "status is required", "status"),
        (
            "/users/7/collection/3", {"status": "wanted", "extra": True}, True,
            400, "unknown field: extra", "extra",
        ),
        (
            "/users/7/collection/3", {"status": "borrowed"}, True, 422,
            "status must be owned, played or wanted", "status",
        ),
        (
            "/users/7/collection/99999", {"status": "wanted"}, True, 404,
            "game not found", "game_id",
        ),
        (
            "/users/2/collection/3", {"status": "wanted"}, True, 403,
            "you can only change your own collection", None,
        ),
    ],
    ids=("signed-out", "missing-status", "extra-field", "invalid-status", "unknown-game", "wrong-owner"),
)
def test_rejected_put_leaves_collections_unchanged(
    app, client, player_7_headers, existing_entries, path, payload, signed_in, status, message, field
):
    headers = player_7_headers if signed_in else {}
    response = client.put(path, headers=headers, json=payload)
    assert_error(response, status, message, field)
    assert collection_snapshot(app) == existing_entries


def test_public_get_filters_and_paginates_one_players_collection(app, client):
    with app.app_context():
        db.session.add_all(
            [
                CollectionEntry(user_id=7, game_id=3, status="wanted"),
                CollectionEntry(user_id=7, game_id=5, status="played"),
                CollectionEntry(user_id=2, game_id=3, status="wanted"),
            ]
        )
        db.session.commit()

    filtered = client.get("/users/7/collection?status=wanted&page=1")
    assert filtered.status_code == 200
    assert filtered.get_json() == {
        "items": [{"user_id": 7, "game_id": 3, "status": "wanted"}],
        "page": 1,
        "size": 20,
        "total": 1,
    }

    page = client.get("/users/7/collection?page=2&size=1")
    assert page.status_code == 200
    assert page.get_json() == {
        "items": [{"user_id": 7, "game_id": 5, "status": "played"}],
        "page": 2,
        "size": 1,
        "total": 2,
    }


@pytest.mark.parametrize(
    ("path", "status", "message", "field"),
    [
        ("/users/7/collection?status=borrowed", 422, "status must be owned, played or wanted", "status"),
        ("/users/99999/collection", 404, "user not found", "id"),
    ],
    ids=("invalid-filter", "unknown-player"),
)
def test_public_get_reports_errors(client, path, status, message, field):
    assert_error(client.get(path), status, message, field)


def test_owner_delete_removes_only_the_collection_entry(app, client, player_7_headers, existing_entries):
    with app.app_context():
        db.session.add(CollectionEntry(user_id=7, game_id=5, status="wanted"))
        db.session.commit()
    survivors = [
        row for row in collection_snapshot(app)
        if (row.user_id, row.game_id) != (7, 3)
    ]
    assert {(row.user_id, row.game_id) for row in survivors} == {(7, 5), (2, 3)}

    response = client.delete("/users/7/collection/3", headers=player_7_headers)
    assert response.status_code == 204
    assert response.data == b""
    assert collection_snapshot(app) == survivors
    with app.app_context():
        assert db.session.get(Game, 3) is not None


@pytest.mark.parametrize(
    ("path", "signed_in", "status", "message", "field"),
    [
        ("/users/7/collection/3", False, 401, "authentication required", None),
        ("/users/2/collection/3", True, 403, "you can only change your own collection", None),
        ("/users/7/collection/5", True, 404, "collection entry not found", "game_id"),
        ("/users/2/collection/5", True, 404, "collection entry not found", "game_id"),
    ],
    ids=("signed-out", "wrong-owner", "missing-entry", "missing-entry-other-owner"),
)
def test_rejected_delete_leaves_collections_unchanged(
    app, client, player_7_headers, existing_entries, path, signed_in, status, message, field
):
    headers = player_7_headers if signed_in else {}
    response = client.delete(path, headers=headers)
    assert_error(response, status, message, field)
    assert collection_snapshot(app) == existing_entries
