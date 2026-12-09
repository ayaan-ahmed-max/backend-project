"""Review and rating endpoint tests (Victor, Task 5 taken over from Zeeshan).
Uses the real seed data from the root conftest.py; codes and messages follow
design_docs/zeeshan_d2_rows.md.

Seed used here: review 12 = user 7 on game 3, 8/10, "Great story, slow start." (13:00);
review 15 = user 2 on game 3, 6/10, no text (13:05). Game 3 averages 7.0.
Game 20 has no reviews. User 1 is the maintainer.
"""

import pytest

from app.extensions import db
from app.reviews.models import Review
from app.reviews.routes import get_rating

RATING_ERROR = "rating must be a whole number between 1 and 10"

REVIEW_12 = {
    "id": 12, "user_id": 7, "game_id": 3, "rating": 8, "body": "Great story, slow start.",
    "created_at": "2026-11-17T13:00:00Z", "updated_at": "2026-11-17T13:00:00Z",
}


def assert_error(response, code, message, field=None):
    """The team's shared error body: {"error": {"code", "message", "field"}}."""
    assert response.status_code == code, response.get_json()
    assert response.get_json() == {"error": {"code": code, "message": message, "field": field}}


def rating_of(client, game_id=3):
    return client.get(f"/games/{game_id}/rating").get_json()


def review_12(client):
    items = client.get("/games/3/reviews").get_json()["items"]
    return next(item for item in items if item["id"] == 12)


# ------------------------------------------------------- GET /games/{id}/rating

def test_rating_is_the_average_of_the_reviews(client):
    response = client.get("/games/3/rating")
    assert response.status_code == 200
    assert response.get_json() == {"game_id": 3, "average_rating": 7.0, "review_count": 2}


def test_rating_with_no_reviews_is_null(client):
    assert rating_of(client, 20) == {"game_id": 20, "average_rating": None, "review_count": 0}


@pytest.mark.parametrize("url, code, message", [
    ("/games/abc/rating", 400, "id must be an integer"),
    ("/games/99999/rating", 404, "game not found"),
])
def test_rating_errors(client, url, code, message):
    assert_error(client.get(url), code, message, "id")


def test_get_rating_rounds_halves_up(seeded_app):
    # 8 + 6 + 5 + 6 = 25, 25 / 4 = 6.25 -> 6.3 (Python's round() would give 6.2)
    db.session.add_all([Review(user_id=3, game_id=3, rating=5), Review(user_id=4, game_id=3, rating=6)])
    db.session.commit()
    assert get_rating(3) == {"game_id": 3, "average_rating": 6.3, "review_count": 4}


def test_get_rating_to_one_decimal_place(seeded_app):
    # 8 + 6 + 9 = 23, 23 / 3 = 7.666... -> 7.7
    db.session.add(Review(user_id=3, game_id=3, rating=9))
    db.session.commit()
    assert get_rating(3)["average_rating"] == 7.7


# ------------------------------------------------------ GET /games/{id}/reviews

def test_list_reviews_newest_first(client):
    response = client.get("/games/3/reviews?page=1")
    assert response.status_code == 200
    body = response.get_json()
    assert (body["page"], body["size"], body["total"]) == (1, 20, 2)
    assert body["items"] == [
        {"id": 15, "user_id": 2, "game_id": 3, "rating": 6, "body": None,
         "created_at": "2026-11-17T13:05:00Z", "updated_at": "2026-11-17T13:05:00Z"},
        REVIEW_12,
    ]


def test_list_reviews_game_with_none_is_empty(client):
    response = client.get("/games/20/reviews")
    assert response.status_code == 200
    assert response.get_json() == {"items": [], "page": 1, "size": 20, "total": 0}


def test_list_reviews_paging(client):
    body = client.get("/games/3/reviews?page=2&size=1").get_json()
    assert [item["id"] for item in body["items"]] == [12]
    assert body["total"] == 2


@pytest.mark.parametrize("url, code, message, field", [
    ("/games/abc/reviews", 400, "id must be an integer", "id"),
    ("/games/3/reviews?page=abc", 400, "page must be an integer", "page"),
    ("/games/3/reviews?page=0", 422, "page must be 1 or more", "page"),
    ("/games/3/reviews?size=500", 422, "size must be between 1 and 100", "size"),
    ("/games/99999/reviews", 404, "game not found", "id"),
])
def test_list_reviews_errors(client, url, code, message, field):
    assert_error(client.get(url), code, message, field)


# ----------------------------------------------------- POST /games/{id}/reviews

def test_write_a_review(client, login):
    response = client.post("/games/3/reviews", json={"rating": 10, "body": "  Best roguelike.  "},
                           headers=login(4))
    assert response.status_code == 201
    review = response.get_json()
    assert set(review) == {"id", "user_id", "game_id", "rating", "body", "created_at", "updated_at"}
    assert (review["user_id"], review["game_id"], review["rating"], review["body"]) == (4, 3, 10, "Best roguelike.")
    assert review["updated_at"] == review["created_at"]

    assert client.get("/games/3/reviews").get_json()["items"][0]["id"] == review["id"]
    assert rating_of(client) == {"game_id": 3, "average_rating": 8.0, "review_count": 3}  # (8 + 6 + 10) / 3


def test_write_a_review_without_text(client, login):
    response = client.post("/games/20/reviews", json={"rating": 3}, headers=login(4))
    assert response.status_code == 201
    assert response.get_json()["body"] is None
    assert rating_of(client, 20) == {"game_id": 20, "average_rating": 3.0, "review_count": 1}


@pytest.mark.parametrize("body", [None, "", "   "])
def test_empty_text_is_stored_as_no_text(client, login, body):
    response = client.post("/games/20/reviews", json={"rating": 3, "body": body}, headers=login(4))
    assert response.status_code == 201
    assert response.get_json()["body"] is None


def test_whole_number_written_as_a_decimal_is_accepted(client, login):
    response = client.post("/games/20/reviews", json={"rating": 8.0}, headers=login(4))
    assert response.status_code == 201
    assert response.get_json()["rating"] == 8


@pytest.mark.parametrize("rating", [1, 10])
def test_lowest_and_highest_ratings(client, login, rating):
    response = client.post("/games/20/reviews", json={"rating": rating}, headers=login(4))
    assert response.status_code == 201


def test_text_of_2000_characters_is_allowed(client, login):
    response = client.post("/games/20/reviews", json={"rating": 5, "body": "x" * 2000}, headers=login(4))
    assert response.status_code == 201


def test_write_a_review_no_token(client):
    assert_error(client.post("/games/3/reviews", json={"rating": 8}), 401, "authentication required")


@pytest.mark.parametrize("data, code, message, field", [
    ({"body": "No score"}, 400, "rating is required", "rating"),
    ({"rating": 8, "extra": True}, 400, "unknown field: extra", "extra"),
    ({"rating": 8, "user_id": 2}, 400, "unknown field: user_id", "user_id"),
    ({"rating": "eight"}, 400, "rating must be a number", "rating"),
    ({"rating": "8"}, 400, "rating must be a number", "rating"),
    ({"rating": True}, 400, "rating must be a number", "rating"),  # Python counts True as 1
    ({"rating": None}, 400, "rating must be a number", "rating"),
    ({"rating": 8, "body": 5}, 400, "body must be a string", "body"),
    ({"rating": 11}, 422, RATING_ERROR, "rating"),
    ({"rating": 0}, 422, RATING_ERROR, "rating"),
    ({"rating": -3}, 422, RATING_ERROR, "rating"),
    ({"rating": 7.5}, 422, RATING_ERROR, "rating"),  # a number, but not a whole one
    ({"rating": 8, "body": "x" * 2001}, 422, "body must be 2000 characters or fewer", "body"),
])
def test_write_a_review_invalid_body(client, login, data, code, message, field):
    assert_error(client.post("/games/20/reviews", json=data, headers=login(4)), code, message, field)
    assert rating_of(client, 20)["review_count"] == 0  # nothing was saved


def test_write_a_review_body_not_an_object(client, login):
    response = client.post("/games/3/reviews", json=[8], headers=login(4))
    assert_error(response, 400, "request body must be a JSON object")


def test_write_a_review_unknown_game(client, login):
    assert_error(client.post("/games/99999/reviews", json={"rating": 8}, headers=login(4)),
                 404, "game not found", "id")


def test_write_a_review_checks_body_before_game(client, login):
    assert_error(client.post("/games/99999/reviews", json={"rating": 11}, headers=login(4)),
                 422, RATING_ERROR, "rating")


def test_second_review_of_the_same_game(client, login):
    response = client.post("/games/3/reviews", json={"rating": 5}, headers=login(7))
    assert_error(response, 409, "you have already reviewed this game")
    assert review_12(client) == REVIEW_12  # the first review is unchanged
    assert rating_of(client)["review_count"] == 2


def test_same_player_can_review_another_game(client, login):
    assert client.post("/games/5/reviews", json={"rating": 9}, headers=login(7)).status_code == 201


# ------------------------------------------------------------ PUT /reviews/{id}

def test_replace_own_review(client, login):
    response = client.put("/reviews/12", json={"rating": 9, "body": "Better on a second play."},
                          headers=login(7))
    assert response.status_code == 200
    review = response.get_json()
    assert (review["id"], review["rating"], review["body"]) == (12, 9, "Better on a second play.")
    assert review["created_at"] == "2026-11-17T13:00:00Z"  # unchanged
    assert review["updated_at"] > review["created_at"]  # set to now
    assert rating_of(client)["average_rating"] == 7.5  # (9 + 6) / 2


def test_replace_without_text_clears_it(client, login):
    response = client.put("/reviews/12", json={"rating": 8}, headers=login(7))
    assert response.status_code == 200
    assert response.get_json()["body"] is None


def test_replace_no_token(client):
    assert_error(client.put("/reviews/12", json={"rating": 9}), 401, "authentication required")


@pytest.mark.parametrize("data, code, message, field", [
    ({"body": "No score"}, 400, "rating is required", "rating"),
    ({"rating": 9, "extra": True}, 400, "unknown field: extra", "extra"),
    ({"rating": 9, "game_id": 5}, 400, "unknown field: game_id", "game_id"),
    ({"rating": False}, 400, "rating must be a number", "rating"),
    ({"rating": 11}, 422, RATING_ERROR, "rating"),
    ({"rating": 9.5}, 422, RATING_ERROR, "rating"),
])
def test_replace_invalid_body(client, login, data, code, message, field):
    assert_error(client.put("/reviews/12", json=data, headers=login(7)), code, message, field)
    assert review_12(client) == REVIEW_12


@pytest.mark.parametrize("url, code, message, field", [
    ("/reviews/abc", 400, "id must be an integer", "id"),
    ("/reviews/99999", 404, "review not found", "id"),
])
def test_replace_bad_review_id(client, login, url, code, message, field):
    assert_error(client.put(url, json={"rating": 9}, headers=login(7)), code, message, field)


@pytest.mark.parametrize("user_id", [2, 1])  # another player, and the maintainer
def test_replace_someone_elses_review(client, login, user_id):
    response = client.put("/reviews/12", json={"rating": 1}, headers=login(user_id))
    assert_error(response, 403, "you can only change your own review")
    assert review_12(client) == REVIEW_12


# --------------------------------------------------------- DELETE /reviews/{id}

def test_delete_own_review(client, login):
    response = client.delete("/reviews/12", headers=login(7))
    assert response.status_code == 204
    assert response.data == b""
    # the average and count change straight away
    assert rating_of(client) == {"game_id": 3, "average_rating": 6.0, "review_count": 1}


def test_review_again_after_deleting(client, login):
    headers = login(7)
    client.delete("/reviews/12", headers=headers)
    assert client.post("/games/3/reviews", json={"rating": 9}, headers=headers).status_code == 201


def test_delete_no_token(client):
    assert_error(client.delete("/reviews/12"), 401, "authentication required")


@pytest.mark.parametrize("url, code, message, field", [
    ("/reviews/abc", 400, "id must be an integer", "id"),
    ("/reviews/99999", 404, "review not found", "id"),
])
def test_delete_bad_review_id(client, login, url, code, message, field):
    assert_error(client.delete(url, headers=login(7)), code, message, field)


@pytest.mark.parametrize("user_id", [7, 1])  # another player, and the maintainer
def test_delete_someone_elses_review(client, login, user_id):
    response = client.delete("/reviews/15", headers=login(user_id))
    assert_error(response, 403, "you can only change your own review")
    assert rating_of(client)["review_count"] == 2  # review 15 is still there


# ------------------------------------------------------------ database rules

def test_database_blocks_a_second_review_even_without_the_route(seeded_app):
    """UNIQUE (user_id, game_id) backs up the 409 check in the route."""
    from sqlalchemy.exc import IntegrityError

    db.session.add(Review(user_id=7, game_id=3, rating=5))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


@pytest.mark.parametrize("rating", [0, 11, 7.5])
def test_database_blocks_bad_ratings_even_without_the_route(seeded_app, rating):
    """The CHECKs back up the 422 checks in the route."""
    from sqlalchemy.exc import IntegrityError

    db.session.add(Review(user_id=4, game_id=3, rating=rating))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()
