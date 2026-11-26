"""Victor: forums, threads and posts (routes).

Must endpoints:
    GET  /games/{id}/threads    list a game's threads, newest first
    POST /games/{id}/threads    start a thread (title + first post, one transaction)
    GET  /threads/{id}/posts    list a thread's posts, oldest first
    POST /threads/{id}/posts    reply to a thread

Checks run in the team's order: 401, 400, 422, 404 (then 403, 409 for the Should routes).
"""

from flask import Blueprint, g, request
from sqlalchemy.orm import joinedload

from app.auth import login_required
from app.catalogue.models import Game
from app.errors import ApiError, reject_unknown_fields, require_fields
from app.extensions import db
from app.forums.models import Post, Thread
from app.paging import get_page_args, paginate_query

bp = Blueprint("forums", __name__)  # registered in create_app() in app/__init__.py

TITLE_MAX = 200
BODY_MAX = 5000


# ------------------------------------------------------------------ helpers

def parse_id(value):
    """Path id "abc" -> 400. Routes take ids as text, because <int:id> would turn "abc" into a 404."""
    try:
        return int(value)
    except ValueError:
        raise ApiError(400, "id must be an integer", "id")


def clean_text(data, name, max_length):
    """Check one text field from the body and return it trimmed.
    Not text -> 400; empty after trimming or too long -> 422."""
    value = data[name]
    if not isinstance(value, str):
        raise ApiError(400, f"{name} must be a string", name)
    value = value.strip()  # "   " counts as empty
    if not value:
        raise ApiError(422, f"{name} must not be empty", name)
    if len(value) > max_length:
        raise ApiError(422, f"{name} must be {max_length} characters or fewer", name)
    return value


def find_or_404(model, record_id, message):
    record = db.session.get(model, record_id)
    if record is None:
        raise ApiError(404, message, "id")
    return record


def thread_list_item(thread):
    return thread.to_dict(list_item=True)


def post_list_item(post):
    return post.to_dict(list_item=True)


# ------------------------------------------------------------------ threads

@bp.get("/games/<game_id>/threads")
def list_threads(game_id):
    game_id = parse_id(game_id)  # 400
    get_page_args(request)  # 400 / 422 for page and size, before the 404 below
    find_or_404(Game, game_id, "game not found")  # 404

    query = (
        db.select(Thread)
        .where(Thread.game_id == game_id)
        .options(joinedload(Thread.author))  # usernames come in the same query, not one per thread
        .order_by(Thread.created_at.desc(), Thread.id.desc())  # newest first; id breaks ties
    )
    return paginate_query(request, query, thread_list_item)


@bp.post("/games/<game_id>/threads")
@login_required  # 401
def create_thread(game_id):
    game_id = parse_id(game_id)

    data = request.get_json()  # missing or broken JSON -> 400 from the shared handlers
    reject_unknown_fields(data, ("title", "body"))  # 400
    require_fields(data, ("title", "body"))  # 400
    title = clean_text(data, "title", TITLE_MAX)  # 400 / 422
    body = clean_text(data, "body", BODY_MAX)

    find_or_404(Game, game_id, "game not found")  # 404

    # The thread and its first post are saved together in one commit,
    # so a thread is never empty: either both are saved or neither is.
    thread = Thread(game_id=game_id, user_id=g.user.id, title=title)
    first_post = Post(thread=thread, user_id=g.user.id, body=body)
    db.session.add_all([thread, first_post])
    db.session.commit()

    result = thread.to_dict()
    result["first_post"] = first_post.to_dict()
    return result, 201


# -------------------------------------------------------------------- posts

@bp.get("/threads/<thread_id>/posts")
def list_posts(thread_id):
    thread_id = parse_id(thread_id)  # 400
    get_page_args(request)  # 400 / 422
    find_or_404(Thread, thread_id, "thread not found")  # 404

    query = (
        db.select(Post)
        .where(Post.thread_id == thread_id)
        .options(joinedload(Post.author))
        .order_by(Post.created_at, Post.id)  # oldest first, so the conversation reads in order
    )
    return paginate_query(request, query, post_list_item)


@bp.post("/threads/<thread_id>/posts")
@login_required  # 401
def create_post(thread_id):
    thread_id = parse_id(thread_id)

    data = request.get_json()
    reject_unknown_fields(data, ("body",))  # 400, e.g. user_id: the author always comes from the token
    require_fields(data, ("body",))  # 400
    body = clean_text(data, "body", BODY_MAX)  # 400 / 422

    find_or_404(Thread, thread_id, "thread not found")  # 404

    post = Post(thread_id=thread_id, user_id=g.user.id, body=body)
    db.session.add(post)
    db.session.commit()
    return post.to_dict(), 201
