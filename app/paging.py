import flask
from sqlalchemy import Select
from app.errors import ApiError
from typing import Any, Callable
from app.extensions import db

def get_page_args(request: flask.Request) -> tuple[int, int]:
    """
    Extracts pagination parameters from the request object.
    Returns a tuple of (page: int, size: int).
    Page below 1 will raise `ApiError(422, "page must be 1 or more", "page")`.
    Size outside the range of 1-100 will raise `ApiError(422, "size must be between 1 and 100", "size")`.
    """

    page = 1
    size = 20

    try:
        page = int(request.args.get('page', 1))
    except ValueError:
        raise ApiError(400, "page must be an integer", "page")

    try:
        size = int(request.args.get('size', 20))
    except ValueError:
        raise ApiError(400, "size must be an integer", "size")

    if page < 1:
        raise ApiError(422, "page must be 1 or more", "page")
    if size < 1 or size > 100:
        raise ApiError(422, "size must be between 1 and 100", "size")

    return max(page, 1), max(size, 1)

def paginate_query(request: flask.Request, query: Select, to_dict: Callable[[Any], dict]) -> dict:
    """
    Paginates a SQLAlchemy query and converts the results to a dictionary.

    Args:
        request: The Flask request object.
        query: The SQLAlchemy select query to paginate.
        to_dict: A function that converts a model instance to a dictionary.

    Returns:
        A dictionary containing the paginated results.
    """

    page, size = get_page_args(request)
    pagination = db.paginate(query, page=page, per_page=size, error_out=False)

    return {
        "items": [to_dict(item) for item in pagination.items],
        "page": pagination.page,
        "size": pagination.per_page,
        "total": pagination.total
    }