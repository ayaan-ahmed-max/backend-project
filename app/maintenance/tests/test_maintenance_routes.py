"""Catalogue maintenance tests for FR1, FR7, FR8 and NFR4.

Uses the shared seeded, in-memory database fixtures.
"""

import pytest

from app.catalogue.models import Game
from app.extensions import db
from app.maintenance.models import (
    CatalogueChange,
    GamePlatform,
    Platform,
)


def assert_error(response, status, message, field=None):
    assert response.status_code == status
    assert response.get_json() == {
        "error": {
            "code": status,
            "message": message,
            "field": field,
        }
    }


def history_rows(game_id):
    return db.session.execute(
        db.select(CatalogueChange)
        .where(CatalogueChange.game_id == game_id)
        .order_by(CatalogueChange.id)
    ).scalars().all()


# --------------------------------------------------
# POST /games
# --------------------------------------------------

def test_create_game(client, login):
    response = client.post(
        "/games",
        headers=login(1),
        json={"title": "Pytest Game", "description": None},
    )

    assert response.status_code == 201
    body = response.get_json()

    assert body["title"] == "Pytest Game"
    assert body["description"] is None
    assert body["developer"] is None
    assert body["publisher"] is None

    game = db.session.get(Game, body["id"])
    assert game is not None
    assert game.title == "Pytest Game"


# --------------------------------------------------
# POST and PATCH validation
# --------------------------------------------------

@pytest.mark.parametrize(
    "method,path",
    [("POST", "/games"), ("PATCH", "/games/3")],
)
@pytest.mark.parametrize(
    "field",
    ["title", "description", "developer", "publisher"],
)
@pytest.mark.parametrize(
    "value",
    [5, True, [], {}],
    ids=["integer", "boolean", "array", "object"],
)
def test_wrong_game_field_types(
    client, login, method, path, field, value
):
    payload = {"title": "Valid Game"}
    payload[field] = value

    original_title = db.session.get(Game, 3).title
    original_count = db.session.query(Game).count()

    response = client.open(
        path,
        method=method,
        headers=login(1),
        json=payload,
    )

    message = (
        "title must be a string"
        if field == "title"
        else f"{field} must be a string or null"
    )

    assert_error(response, 400, message, field)
    assert db.session.query(Game).count() == original_count
    assert db.session.get(Game, 3).title == original_title
    assert history_rows(3) == []


@pytest.mark.parametrize(
    "method,path",
    [("POST", "/games"), ("PATCH", "/games/3")],
)
@pytest.mark.parametrize(
    "field,value,status,message",
    [
        ("title", None, 400, "title must be a string"),
        ("title", "   ", 422, "title must not be blank"),
        ("title", "x" * 201, 422,
         "title must be 200 characters or fewer"),
        ("developer", "x" * 256, 422,
         "developer must be 255 characters or fewer"),
        ("publisher", "x" * 256, 422,
         "publisher must be 255 characters or fewer"),
    ],
)
def test_game_validation(
    client, login, method, path,
    field, value, status, message
):
    payload = {"title": "Valid Game"}
    payload[field] = value

    response = client.open(
        path,
        method=method,
        headers=login(1),
        json=payload,
    )

    assert_error(response, status, message, field)


@pytest.mark.parametrize(
    "method,path,payload,message,field",
    [
        ("POST", "/games", {},
         "title is required", "title"),
        ("PATCH", "/games/3", {},
         "at least one accepted field is required", None),
        ("POST", "/games",
         {"title": "Game", "extra": True},
         "unknown field: extra", "extra"),
    ],
)
def test_missing_and_unknown_fields(
    client, login, method, path, payload, message, field
):
    response = client.open(
        path, method=method,
        headers=login(1), json=payload,
    )
    assert_error(response, 400, message, field)


# --------------------------------------------------
# Authentication and maintainer permissions
# --------------------------------------------------

@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "/games"),
        ("PATCH", "/games/3"),
        ("GET", "/games/3/history"),
        ("DELETE", "/games/20"),
        ("PUT", "/games/3/platforms/2"),
        ("DELETE", "/games/3/platforms/2"),
    ],
)
@pytest.mark.parametrize("user_id", [None, 7])
def test_maintenance_permissions(
    client, login, method, path, user_id
):
    headers = {} if user_id is None else login(user_id)

    response = client.open(
        path,
        method=method,
        headers=headers,
    )

    if user_id is None:
        assert_error(response, 401, "authentication required")
    else:
        assert_error(response, 403, "maintainer access required")


# --------------------------------------------------
# PATCH /games/{id}
# --------------------------------------------------

def test_update_game_and_history(client, login):
    headers = login(1)
    payload = {"title": "Updated Hades", "developer": None}

    response = client.patch(
        "/games/3", headers=headers, json=payload
    )

    assert response.status_code == 200
    assert response.get_json()["title"] == "Updated Hades"

    game = db.session.get(Game, 3)
    assert game.title == "Updated Hades"
    assert game.developer is None

    changes = history_rows(3)
    assert len(changes) == 2

    actual = {
        row.field: (row.old_value, row.new_value)
        for row in changes
    }

    assert actual == {
        "title": ("Hades", "Updated Hades"),
        "developer": ("Supergiant Games", None),
    }

    assert all(row.maintainer_id == 1 for row in changes)
    assert all(row.changed_at is not None for row in changes)

    repeated = client.patch(
        "/games/3", headers=headers, json=payload
    )

    assert repeated.status_code == 200
    assert len(history_rows(3)) == 2


# --------------------------------------------------
# GET /platforms
# --------------------------------------------------

def test_public_platform_listing(client):
    response = client.get("/platforms")

    assert response.status_code == 200
    assert response.get_json() == {
        "items": [
            {"id": 1, "name": "PC"},
            {"id": 2, "name": "PlayStation 5"},
            {"id": 3, "name": "Xbox Series X|S"},
            {"id": 4, "name": "Switch"},
            {"id": 5, "name": "Mobile"},
        ],
        "page": 1,
        "size": 20,
        "total": 5,
    }


def test_platform_pagination(client):
    response = client.get("/platforms?page=2&size=2")

    assert response.status_code == 200
    assert response.get_json() == {
        "items": [
            {"id": 3, "name": "Xbox Series X|S"},
            {"id": 4, "name": "Switch"},
        ],
        "page": 2,
        "size": 2,
        "total": 5,
    }


# --------------------------------------------------
# GET /games/{id}/history
# --------------------------------------------------

def test_empty_history(client, login):
    response = client.get(
        "/games/3/history", headers=login(1)
    )

    assert response.status_code == 200
    assert response.get_json() == {
        "items": [], "page": 1, "size": 20, "total": 0
    }


def test_history_response_and_pagination(client, login):
    headers = login(1)

    for title in ["First title", "Second title"]:
        response = client.patch(
            "/games/3",
            headers=headers,
            json={"title": title},
        )
        assert response.status_code == 200

    response = client.get(
        "/games/3/history?page=2&size=1",
        headers=headers,
    )

    assert response.status_code == 200
    body = response.get_json()

    assert body["page"] == 2
    assert body["size"] == 1
    assert body["total"] == 2

    item, = body["items"]

    assert set(item) == {
        "id", "game_id", "maintainer_id", "field",
        "old_value", "new_value", "changed_at",
    }

    assert item["game_id"] == 3
    assert item["maintainer_id"] == 1
    assert item["field"] == "title"
    assert item["old_value"] == "First title"
    assert item["new_value"] == "Second title"
    assert item["changed_at"].endswith("Z")


@pytest.mark.parametrize(
    "path", ["/platforms", "/games/3/history"]
)
@pytest.mark.parametrize(
    "query,status,message,field",
    [
        ("page=abc", 400, "page must be an integer", "page"),
        ("size=abc", 400, "size must be an integer", "size"),
        ("page=0", 422, "page must be 1 or more", "page"),
        ("size=101", 422,
         "size must be between 1 and 100", "size"),
    ],
)
def test_pagination_errors(
    client, login, path, query, status, message, field
):
    response = client.get(
        f"{path}?{query}", headers=login(1)
    )
    assert_error(response, status, message, field)


# --------------------------------------------------
# PUT and DELETE game-platform associations
# --------------------------------------------------

def test_platform_association_lifecycle(client, login):
    headers = login(1)
    path = "/games/3/platforms/2"

    assert db.session.get(GamePlatform, (3, 2)) is None

    steps = [
        ("2021-08-13", 201),
        ("2025-03-15", 200),
        ("2025-03-15", 200),
        (None, 200),
    ]

    for release_date, status in steps:
        response = client.put(
            path,
            headers=headers,
            json={"release_date": release_date},
        )

        assert response.status_code == status
        assert response.get_json() == {
            "game_id": 3,
            "platform_id": 2,
            "release_date": release_date,
        }

        link = db.session.get(GamePlatform, (3, 2))
        assert link is not None
        stored_date = (
            link.release_date.isoformat()
            if link.release_date is not None
            else None
        )
        assert stored_date == release_date

    assert len(history_rows(3)) == 3

    response = client.delete(path, headers=headers)
    assert response.status_code == 204
    assert response.data == b""

    assert db.session.get(GamePlatform, (3, 2)) is None
    assert db.session.get(Game, 3) is not None
    assert db.session.get(Platform, 2) is not None

    response = client.put(
        path, headers=headers, json={"release_date": None}
    )
    assert response.status_code == 201

    assert client.delete(
        path, headers=headers
    ).status_code == 204

    changes = history_rows(3)

    assert all(row.field == "platform 2" for row in changes)
    assert all(row.maintainer_id == 1 for row in changes)

    assert [
        (row.old_value, row.new_value)
        for row in changes
    ] == [
        ("not linked", "linked, 2021-08-13"),
        ("linked, 2021-08-13", "linked, 2025-03-15"),
        ("linked, 2025-03-15", "linked, no date"),
        ("linked, no date", "not linked"),
        ("not linked", "linked, no date"),
        ("linked, no date", "not linked"),
    ]

    assert_error(
        client.delete(path, headers=headers),
        404, "game-platform association not found",
        "platform_id",
    )

    assert len(history_rows(3)) == 6


@pytest.mark.parametrize(
    "payload,status,message,field",
    [
        ({}, 400, "release_date is required", "release_date"),
        ({"release_date": None, "unexpected": True},
         400, "unknown field: unexpected", "unexpected"),
        ({"release_date": "not-a-date"}, 422,
         "release_date must use YYYY-MM-DD format",
         "release_date"),
        ({"release_date": "2026-02-30"}, 422,
         "release_date must use YYYY-MM-DD format",
         "release_date"),
        ({"release_date": "20261205"}, 422,
         "release_date must use YYYY-MM-DD format",
         "release_date"),
    ],
)
def test_invalid_platform_updates(
    client, login, payload, status, message, field
):
    response = client.put(
        "/games/3/platforms/2",
        headers=login(1),
        json=payload,
    )

    assert_error(response, status, message, field)
    assert db.session.get(GamePlatform, (3, 2)) is None
    assert history_rows(3) == []


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
@pytest.mark.parametrize(
    "path,status,message,field",
    [
        ("/games/abc/platforms/2", 400,
         "id must be an integer", "id"),
        ("/games/3/platforms/abc", 400,
         "platform_id must be an integer", "platform_id"),
        ("/games/99999/platforms/2", 404,
         "game not found", "id"),
        ("/games/3/platforms/99999", 404,
         "platform not found", "platform_id"),
    ],
)
def test_platform_resource_errors(
    client, login, method, path, status, message, field
):
    response = client.open(
        path, method=method, headers=login(1),
        json={"release_date": None},
    )

    assert_error(response, status, message, field)


# --------------------------------------------------
# DELETE /games/{id}
# --------------------------------------------------

def test_delete_unprotected_game(client, login):
    headers = login(1)

    created = client.post(
        "/games", headers=headers,
        json={"title": "Disposable pytest game"},
    )
    assert created.status_code == 201
    game_id = created.get_json()["id"]

    linked = client.put(
        f"/games/{game_id}/platforms/2",
        headers=headers,
        json={"release_date": None},
    )
    assert linked.status_code == 201

    change_id = history_rows(game_id)[0].id

    response = client.delete(
        f"/games/{game_id}", headers=headers
    )

    assert response.status_code == 204
    assert response.data == b""

    db.session.expire_all()

    assert db.session.get(Game, game_id) is None
    assert db.session.get(GamePlatform, (game_id, 2)) is None
    assert db.session.get(Platform, 2) is not None

    change = db.session.get(CatalogueChange, change_id)
    assert change is not None
    assert change.game_id is None


def test_protected_game_deletion(client, login):
    headers = login(1)

    response = client.delete("/games/3", headers=headers)

    assert_error(
        response, 409,
        "game cannot be deleted while dependent records exist",
        "id",
    )

    assert db.session.get(Game, 3).title == "Hades"
    assert db.session.get(GamePlatform, (3, 1)) is not None
    assert db.session.get(GamePlatform, (3, 4)) is not None

    response = client.patch(
        "/games/3", headers=headers,
        json={"title": "Still available"},
    )
    assert response.status_code == 200


@pytest.mark.parametrize(
    "method,suffix",
    [("PATCH", ""), ("DELETE", ""), ("GET", "/history")],
)
@pytest.mark.parametrize(
    "game_id,status,message",
    [
        ("abc", 400, "id must be an integer"),
        ("99999", 404, "game not found"),
    ],
)
def test_game_resource_errors(
    client, login, method, suffix, game_id, status, message
):
    response = client.open(
        f"/games/{game_id}{suffix}",
        method=method,
        headers=login(1),
        json={"title": "Valid title"},
    )

    assert_error(response, status, message, "id")


# --------------------------------------------------
# Release-date type validation regression
# --------------------------------------------------

@pytest.mark.parametrize(
    "value",
    [123, True, [], {}],
    ids=["integer", "boolean", "array", "object"],
)
def test_wrong_release_date_types(client, login, value):
    # Use an existing association to check that invalid input
    # cannot overwrite a known release date.
    link = db.session.get(GamePlatform, (3, 1))
    assert link is not None

    original_date = link.release_date
    original_count = db.session.query(GamePlatform).count()
    original_history_count = db.session.query(CatalogueChange).count()

    response = client.put(
        "/games/3/platforms/1",
        headers=login(1),
        json={"release_date": value},
    )

    assert_error(
        response,
        400,
        "release_date must be a string or null",
        "release_date",
    )

    # Reload database state rather than relying on cached objects.
    db.session.expire_all()

    stored_link = db.session.get(GamePlatform, (3, 1))
    assert stored_link is not None
    assert stored_link.release_date == original_date
    assert db.session.query(GamePlatform).count() == original_count
    assert db.session.query(CatalogueChange).count() == original_history_count
