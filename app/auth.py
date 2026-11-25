from datetime import datetime, timedelta, timezone  # for the token's expiry time
from functools import wraps # keep each route's own name when we wrap it
from types import SimpleNamespace # a quick stand-in object for the user (placeholder only)

import jwt  # PyJWT, builds and signs the login tokens
from flask import current_app, g  # current_app = whichever app is running; g = per-request scratchpad, g.user = whoever is logged in

from app.errors import ApiError

TOKEN_LIFETIME = timedelta(hours=1)  # after this the user has to log in again


def create_token(user):
    """Return a signed login token (JWT) for this user."""
    claims = {
        "sub": str(user.id),  # who the token belongs to; PyJWT needs this to be a string
        "exp": datetime.now(timezone.utc) + TOKEN_LIFETIME,  # when it stops working
    }
    return jwt.encode(claims, current_app.config["SECRET_KEY"], algorithm="HS256")


def login_required(view): # view = the route function this decorator sits on
    """ Make sure someone is logged in, and store them in g.user before the route runs.
    
    PLACEHOLDER: everyone is treated as user 1 until real token login is merged.
    """

    @wraps(view) # without this, Flask would see every protected route as "wrapper"
    def wrapper(*args, **kwargs): # accept whatever the route takes (game_id, review_id...)
        # TODO : read the Bearer token, raise 401 if missing/invalid/expired, load the real user
        g.user = SimpleNamespace(id=1, role="maintainer") # pretend user, so routes can be built now
        return view(*args, **kwargs) # check passed, so run the actual route

    return wrapper # the decorator hands back the wrapped version of the route


def maintainer_required(view):
    """Only let maintainers through. goes UNDER @login_required, because it needs g.user"""

    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.user.role != "maintainer": # logged in, but not a maintainer
            raise ApiError(403, "maintainer access required")
        return view(*args, **kwargs)
    return wrapper


def check_owner(owner_id, message):
    """ Call INSIDE a route, after the record has been found (so a missing record gives 404)
    
    owner_id: the user id that owns the record, e.g review.user_id
    message: your slice's own 403 message from the inventory
    """

    if g.user.id != owner_id: # the logged-in user isnt the owner
        raise ApiError(403, message)
    

