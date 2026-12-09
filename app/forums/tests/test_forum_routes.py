"""Forum endpoint tests (Victor, Task 7). Uses the real seed data from the root conftest.py.

Seed used here: game 3 = Hades, thread 12 on Hades by user 7 with post 40 (user 7)
and reply 41 (user 2). Thread 10 is on game 5, thread 11 on game 7. Game 20 has no threads.
User 1 is the maintainer.
"""

import pytest

from app.extensions import db
from app.forums.models import Post, Thread


def assert_error(response, code, message, field=None):
    """The team's shared error body: {"error": {"code", "message", "field"}}."""
    assert response.status_code == code, response.get_json()
    assert response.get_json() == {"error": {"code": code, "message": message, "field": field}}


def start_thread(client, headers, game_id=3, title="Dash or shield?", body="Which is better early on?"):
    response = client.post(f"/games/{game_id}/threads", json={"title": title, "body": body}, headers=headers)
    assert response.status_code == 201
    return response.get_json()


def post_ids(client, thread_id):
    return [post["id"] for post in client.get(f"/threads/{thread_id}/posts").get_json()["items"]]


# ------------------------------------------------------- GET /games/{id}/threads

def test_list_threads_shows_list_fields(client):
    response = client.get("/games/3/threads")
    assert response.status_code == 200
    assert response.get_json() == {
        "items": [{
            "id": 12, "game_id": 3, "user_id": 7, "username": "pixelknight",
            "title": "Best weapon for a first run?", "created_at": "2026-11-17T11:00:00Z",
            "post_count": 2,
        }],
        "page": 1, "size": 20, "total": 1,
    }


def test_list_threads_newest_first(client, login):
    new = start_thread(client, login(2))
    ids = [thread["id"] for thread in client.get("/games/3/threads").get_json()["items"]]
    assert ids == [new["id"], 12]


def test_list_threads_only_for_that_game(client):
    items = client.get("/games/5/threads").get_json()["items"]
    assert [thread["id"] for thread in items] == [10]


def test_list_threads_game_with_none_is_empty(client):
    response = client.get("/games/20/threads")
    assert response.status_code == 200
    assert response.get_json() == {"items": [], "page": 1, "size": 20, "total": 0}


def test_list_threads_paging(client, login):
    headers = login(7)
    for number in range(3):
        start_thread(client, headers, title=f"Thread {number}")
    body = client.get("/games/3/threads?page=2&size=3").get_json()
    assert (body["page"], body["size"], body["total"]) == (2, 3, 4)
    assert [thread["id"] for thread in body["items"]] == [12]  # the oldest, on the last page


@pytest.mark.parametrize("url, code, message, field", [
    ("/games/abc/threads", 400, "id must be an integer", "id"),
    ("/games/3/threads?page=abc", 400, "page must be an integer", "page"),
    ("/games/3/threads?page=0", 422, "page must be 1 or more", "page"),
    ("/games/3/threads?size=500", 422, "size must be between 1 and 100", "size"),
    ("/games/99999/threads", 404, "game not found", "id"),
    ("/games/99999/threads?page=0", 422, "page must be 1 or more", "page"),  # 422 comes before 404
])
def test_list_threads_errors(client, url, code, message, field):
    assert_error(client.get(url), code, message, field)


# ------------------------------------------------------ POST /games/{id}/threads

def test_create_thread_saves_thread_and_first_post(client, login):
    body = start_thread(client, login(7), title="  Dash or shield?  ", body="  Which is better early on?  ")

    assert set(body) == {"id", "game_id", "user_id", "title", "created_at", "first_post"}
    assert (body["game_id"], body["user_id"], body["title"]) == (3, 7, "Dash or shield?")  # trimmed
    first = body["first_post"]
    assert (first["thread_id"], first["user_id"], first["body"]) == (body["id"], 7, "Which is better early on?")

    listed = client.get("/games/3/threads").get_json()["items"][0]
    assert (listed["id"], listed["post_count"]) == (body["id"], 1)
    assert post_ids(client, body["id"]) == [first["id"]]


def test_create_thread_author_comes_from_the_token(client, login):
    body = start_thread(client, login(2))
    assert body["user_id"] == 2


def test_create_thread_no_token(client):
    response = client.post("/games/3/threads", json={"title": "Hi", "body": "Hello"})
    assert_error(response, 401, "authentication required")


def test_create_thread_bad_token(client):
    response = client.post("/games/3/threads", json={"title": "Hi", "body": "Hello"},
                           headers={"Authorization": "Bearer not-a-token"})
    assert_error(response, 401, "invalid token")


@pytest.mark.parametrize("data, code, message, field", [
    ({"body": "Hello"}, 400, "title is required", "title"),
    ({"title": "Hi"}, 400, "body is required", "body"),
    ({"title": "Hi", "body": "Hello", "user_id": 2}, 400, "unknown field: user_id", "user_id"),
    ({"title": 5, "body": "Hello"}, 400, "title must be a string", "title"),
    ({"title": "   ", "body": "Hello"}, 422, "title must not be empty", "title"),
    ({"title": "Hi", "body": ""}, 422, "body must not be empty", "body"),
    ({"title": "x" * 201, "body": "Hello"}, 422, "title must be 200 characters or fewer", "title"),
    ({"title": "Hi", "body": "x" * 5001}, 422, "body must be 5000 characters or fewer", "body"),
])
def test_create_thread_invalid_body(client, login, data, code, message, field):
    response = client.post("/games/3/threads", json=data, headers=login(7))
    assert_error(response, code, message, field)
    assert client.get("/games/3/threads").get_json()["total"] == 1  # nothing was saved


def test_create_thread_longest_allowed(client, login):
    start_thread(client, login(7), title="x" * 200, body="y" * 5000)


def test_create_thread_broken_json(client, login):
    response = client.post("/games/3/threads", data="{not json", headers=login(7),
                           content_type="application/json")
    assert_error(response, 400, "request body must be valid JSON")


def test_create_thread_unknown_game(client, login):
    response = client.post("/games/99999/threads", json={"title": "Hi", "body": "Hello"}, headers=login(7))
    assert_error(response, 404, "game not found", "id")


def test_create_thread_checks_body_before_game(client, login):
    response = client.post("/games/99999/threads", json={"title": "", "body": "Hello"}, headers=login(7))
    assert_error(response, 422, "title must not be empty", "title")


# ------------------------------------------------------ GET /threads/{id}/posts

def test_list_posts_oldest_first(client):
    response = client.get("/threads/12/posts")
    assert response.status_code == 200
    body = response.get_json()
    assert body["total"] == 2
    assert body["items"] == [
        {"id": 40, "thread_id": 12, "user_id": 7, "username": "pixelknight",
         "body": "I keep dying in Elysium. Which weapon would you start with?",
         "created_at": "2026-11-17T11:00:00Z", "updated_at": "2026-11-17T11:00:00Z"},
        {"id": 41, "thread_id": 12, "user_id": 2, "username": "mira_plays",
         "body": "Shield of Chaos. The block saves you.",
         "created_at": "2026-11-17T11:20:00Z", "updated_at": "2026-11-17T11:20:00Z"},
    ]


@pytest.mark.parametrize("url, code, message, field", [
    ("/threads/abc/posts", 400, "id must be an integer", "id"),
    ("/threads/12/posts?size=0", 422, "size must be between 1 and 100", "size"),
    ("/threads/99999/posts", 404, "thread not found", "id"),
])
def test_list_posts_errors(client, url, code, message, field):
    assert_error(client.get(url), code, message, field)


# ----------------------------------------------------- POST /threads/{id}/posts

def test_reply(client, login):
    response = client.post("/threads/12/posts", json={"body": " Try the bow. "}, headers=login(5))
    assert response.status_code == 201
    post = response.get_json()
    assert set(post) == {"id", "thread_id", "user_id", "body", "created_at", "updated_at"}
    assert (post["thread_id"], post["user_id"], post["body"]) == (12, 5, "Try the bow.")
    assert post_ids(client, 12) == [40, 41, post["id"]]  # added at the end


def test_reply_no_token(client):
    assert_error(client.post("/threads/12/posts", json={"body": "Hi"}), 401, "authentication required")


@pytest.mark.parametrize("data, code, message, field", [
    ({}, 400, "body is required", "body"),
    ({"body": "Hi", "user_id": 2}, 400, "unknown field: user_id", "user_id"),
    ({"body": ["Hi"]}, 400, "body must be a string", "body"),
    ({"body": "  "}, 422, "body must not be empty", "body"),
    ({"body": "x" * 5001}, 422, "body must be 5000 characters or fewer", "body"),
])
def test_reply_invalid_body(client, login, data, code, message, field):
    assert_error(client.post("/threads/12/posts", json=data, headers=login(7)), code, message, field)
    assert post_ids(client, 12) == [40, 41]


def test_reply_unknown_thread(client, login):
    response = client.post("/threads/99999/posts", json={"body": "Hi"}, headers=login(7))
    assert_error(response, 404, "thread not found", "id")


# ------------------------------------------------------------ PATCH /posts/{id}

def test_edit_own_post(client, login):
    response = client.patch("/posts/41", json={"body": "Shield of Chaos, then Aspect of Beowulf."},
                            headers=login(2))
    assert response.status_code == 200
    post = response.get_json()
    assert post["body"] == "Shield of Chaos, then Aspect of Beowulf."
    assert post["created_at"] == "2026-11-17T11:20:00Z"  # unchanged
    assert post["updated_at"] > post["created_at"]  # set to now


def test_edit_with_the_same_text_still_updates_the_time(client, login):
    response = client.patch("/posts/41", json={"body": "Shield of Chaos. The block saves you."},
                            headers=login(2))
    assert response.status_code == 200
    assert response.get_json()["updated_at"] > "2026-11-17T11:20:00Z"


def test_edit_no_token(client):
    assert_error(client.patch("/posts/41", json={"body": "Hi"}), 401, "authentication required")


@pytest.mark.parametrize("data, code, message, field", [
    ({}, 400, "body is required", "body"),
    ({"body": "Hi", "thread_id": 10}, 400, "unknown field: thread_id", "thread_id"),
    ({"body": ""}, 422, "body must not be empty", "body"),
])
def test_edit_invalid_body(client, login, data, code, message, field):
    assert_error(client.patch("/posts/41", json=data, headers=login(2)), code, message, field)


@pytest.mark.parametrize("url, code, message, field", [
    ("/posts/abc", 400, "id must be an integer", "id"),
    ("/posts/99999", 404, "post not found", "id"),
])
def test_edit_bad_post_id(client, login, url, code, message, field):
    assert_error(client.patch(url, json={"body": "Hi"}, headers=login(7)), code, message, field)


@pytest.mark.parametrize("user_id", [7, 1])  # another player, and the maintainer
def test_edit_someone_elses_post(client, login, user_id):
    response = client.patch("/posts/41", json={"body": "Changed"}, headers=login(user_id))
    assert_error(response, 403, "you can only edit your own posts")
    assert client.get("/threads/12/posts").get_json()["items"][1]["body"] == "Shield of Chaos. The block saves you."


# ----------------------------------------------------------- DELETE /posts/{id}

def test_delete_own_post(client, login):
    response = client.delete("/posts/41", headers=login(2))
    assert response.status_code == 204
    assert response.data == b""
    assert post_ids(client, 12) == [40]


def test_delete_someone_elses_post(client, login):
    assert_error(client.delete("/posts/41", headers=login(7)), 403, "you can only delete your own posts")
    assert post_ids(client, 12) == [40, 41]


def test_maintainer_deletes_a_first_post_and_the_thread_stays(client, login):
    assert client.delete("/posts/40", headers=login(1)).status_code == 204
    assert post_ids(client, 12) == [41]


@pytest.mark.parametrize("url, code, message, field", [
    ("/posts/abc", 400, "id must be an integer", "id"),
    ("/posts/99999", 404, "post not found", "id"),
])
def test_delete_post_bad_id(client, login, url, code, message, field):
    assert_error(client.delete(url, headers=login(7)), code, message, field)


def test_delete_post_no_token(client):
    assert_error(client.delete("/posts/41"), 401, "authentication required")


# --------------------------------------------------------- DELETE /threads/{id}

def test_delete_own_thread_without_replies(client, login):
    headers = login(7)
    thread = start_thread(client, headers)
    client.post(f"/threads/{thread['id']}/posts", json={"body": "Bumping my own thread"}, headers=headers)

    response = client.delete(f"/threads/{thread['id']}", headers=headers)
    assert response.status_code == 204
    assert_error(client.get(f"/threads/{thread['id']}/posts"), 404, "thread not found", "id")


def test_delete_own_thread_with_other_players_replies(client, login):
    response = client.delete("/threads/12", headers=login(7))
    assert_error(response, 409, "thread has replies from other players; ask a maintainer to remove it")
    assert post_ids(client, 12) == [40, 41]


def test_delete_someone_elses_thread(client, login):
    assert_error(client.delete("/threads/12", headers=login(2)), 403, "you can only delete your own threads")


def test_maintainer_deletes_a_thread_and_its_posts(client, login):
    assert client.delete("/threads/12", headers=login(1)).status_code == 204

    assert_error(client.get("/threads/12/posts"), 404, "thread not found", "id")
    assert client.get("/games/3/threads").get_json()["total"] == 0
    # ON DELETE CASCADE removed the posts in the database too, not just the thread
    assert db.session.scalar(db.select(db.func.count(Post.id)).where(Post.thread_id == 12)) == 0
    assert db.session.get(Thread, 12) is None


@pytest.mark.parametrize("url, code, message, field", [
    ("/threads/abc", 400, "id must be an integer", "id"),
    ("/threads/99999", 404, "thread not found", "id"),
])
def test_delete_thread_bad_id(client, login, url, code, message, field):
    assert_error(client.delete(url, headers=login(1)), code, message, field)


def test_delete_thread_no_token(client):
    assert_error(client.delete("/threads/12"), 401, "authentication required")
