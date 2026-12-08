"""Reviews and ratings (routes). Model by Zeeshan; endpoints by Victor, from Zeeshan's D2 rows.

Must endpoints:
    POST /games/{id}/reviews    write a review: rating 1-10, optional text; one per player per game
    GET  /games/{id}/reviews    list a game's reviews, newest first
    GET  /games/{id}/rating     the game's average rating and review count
    PUT  /reviews/{id}          replace your own review's rating and text

Should endpoint:
    DELETE /reviews/{id}        delete your own review

Checks run in the team's order: 401, 400, 422, 404, 403, 409.
get_rating(game_id) is shared: GET /games/{id} uses it for average_rating.
"""

from decimal import ROUND_HALF_UP, Decimal

from flask import Blueprint, g, request
from sqlalchemy.exc import IntegrityError

from app.auth import check_owner, login_required
from app.catalogue.models import Game
from app.errors import ApiError, reject_unknown_fields, require_fields
from app.extensions import db
from app.paging import get_page_args, paginate_query
from app.reviews.models import Review

bp = Blueprint("reviews", __name__)  # registered in create_app() in app/__init__.py

BODY_MAX = 2000
RATING_ERROR = "rating must be a whole number between 1 and 10"


# ------------------------------------------------------------------ helpers

def parse_id(value):
    """Path id "abc" -> 400. Routes take ids as text, because <int:id> would turn "abc" into a 404."""
    try:
        return int(value)
    except ValueError:
        raise ApiError(400, "id must be an integer", "id")


def find_or_404(model, record_id, message):
    record = db.session.get(model, record_id)
    if record is None:
        raise ApiError(404, message, "id")
    return record


def clean_rating(data):
    """Return the rating as an int. Not a number -> 400; not a whole number from 1 to 10 -> 422."""
    rating = data["rating"]
    # bool is a subclass of int in Python, so without this {"rating": true} would pass as 1
    if isinstance(rating, bool) or not isinstance(rating, (int, float)):
        raise ApiError(400, "rating must be a number", "rating")
    if isinstance(rating, float):
        if not rating.is_integer():  # 7.5 is a number, but not a whole one: 422, not 400
            raise ApiError(422, RATING_ERROR, "rating")
        rating = int(rating)  # 8.0 is the whole number 8
    if not 1 <= rating <= 10:
        raise ApiError(422, RATING_ERROR, "rating")
    return rating


def clean_body(data):
    """Return the review text, or None. body is optional: missing, null or blank means no text."""
    body = data.get("body")
    if body is None:
        return None
    if not isinstance(body, str):
        raise ApiError(400, "body must be a string", "body")
    body = body.strip()
    if len(body) > BODY_MAX:
        raise ApiError(422, f"body must be {BODY_MAX} characters or fewer", "body")
    return body or None  # "   " is stored as no text


def iso(value):
    return value.isoformat() + "Z"  # SQLite CURRENT_TIMESTAMP is UTC, e.g. "2026-11-17T13:00:00Z"


def review_to_dict(review):
    return {
        "id": review.id,
        "user_id": review.user_id,
        "game_id": review.game_id,
        "rating": review.rating,
        "body": review.body,
        "created_at": iso(review.created_at),
        "updated_at": iso(review.updated_at),
    }


def get_rating(game_id):
    """A game's community rating: {"game_id", "average_rating", "review_count"}.

    average_rating is to 1 decimal place, or None when the game has no reviews.
    Shared with GET /games/{id}. It doesn't check the game exists: callers do that.
    """
    total, count = db.session.execute(
        db.select(db.func.sum(Review.rating), db.func.count(Review.id))
        .where(Review.game_id == game_id)
    ).one()
    average = None
    if count:
        # Decimal rounds 6.25 up to 6.3; Python's round() would give 6.2
        average = float((Decimal(total) / count).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    return {"game_id": game_id, "average_rating": average, "review_count": count}


# ----------------------------------------------------------------- per game

@bp.post("/games/<game_id>/reviews")
@login_required  # 401
def create_review(game_id):
    game_id = parse_id(game_id)  # 400

    data = request.get_json()  # missing or broken JSON -> 400 from the shared handlers
    reject_unknown_fields(data, ("rating", "body"))  # 400, e.g. user_id: the author comes from the token
    require_fields(data, ("rating",))  # 400
    rating = clean_rating(data)  # 400 / 422
    body = clean_body(data)  # 400 / 422

    find_or_404(Game, game_id, "game not found")  # 404

    already = db.session.scalar(
        db.select(Review.id).where(Review.user_id == g.user.id, Review.game_id == game_id)
    )
    if already:
        raise ApiError(409, "you have already reviewed this game")  # 409, the first review is unchanged

    review = Review(user_id=g.user.id, game_id=game_id, rating=rating, body=body)
    db.session.add(review)
    try:
        db.session.commit()
    except IntegrityError:  # two requests at once: the UNIQUE (user_id, game_id) catches the second
        db.session.rollback()
        raise ApiError(409, "you have already reviewed this game")
    return review_to_dict(review), 201


@bp.get("/games/<game_id>/reviews")
def list_reviews(game_id):
    game_id = parse_id(game_id)  # 400
    get_page_args(request)  # 400 / 422 for page and size, before the 404 below
    find_or_404(Game, game_id, "game not found")  # 404

    query = (
        db.select(Review)
        .where(Review.game_id == game_id)
        .order_by(Review.created_at.desc(), Review.id.desc())  # newest first; id breaks ties
    )
    return paginate_query(request, query, review_to_dict)


@bp.get("/games/<game_id>/rating")
def game_rating(game_id):
    game_id = parse_id(game_id)  # 400
    find_or_404(Game, game_id, "game not found")  # 404
    return get_rating(game_id)


# --------------------------------------------------------------- one review

@bp.put("/reviews/<review_id>")
@login_required  # 401
def replace_review(review_id):
    review_id = parse_id(review_id)  # 400

    data = request.get_json()
    reject_unknown_fields(data, ("rating", "body"))  # 400
    require_fields(data, ("rating",))  # 400
    rating = clean_rating(data)  # 400 / 422
    body = clean_body(data)  # 400 / 422; left out -> the text is cleared (PUT replaces the review)

    review = find_or_404(Review, review_id, "review not found")  # 404
    check_owner(review.user_id, "you can only change your own review")  # 403

    review.rating = rating
    review.body = body
    # set it ourselves: the model has no onupdate, and an unchanged review sends no UPDATE anyway
    review.updated_at = db.func.current_timestamp()
    db.session.commit()
    return review_to_dict(review), 200


@bp.delete("/reviews/<review_id>")
@login_required  # 401
def delete_review(review_id):
    review_id = parse_id(review_id)  # 400
    review = find_or_404(Review, review_id, "review not found")  # 404
    check_owner(review.user_id, "you can only change your own review")  # 403, maintainers included

    db.session.delete(review)  # the game's average and count change straight away
    db.session.commit()
    return "", 204
