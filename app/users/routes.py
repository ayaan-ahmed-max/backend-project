"""Ayaan: users, auth and profiles (routes)."""

import re  # regular expressions, for the email pattern

from flask import Blueprint, request
from sqlalchemy.exc import IntegrityError  # what the database raises when it refuses a write
from werkzeug.security import check_password_hash, generate_password_hash  # one-way password scrambler

from app.errors import ApiError, reject_unknown_fields, require_fields
from app.extensions import db
from app.users.models import User
from app.auth import TOKEN_LIFETIME, check_owner, create_token, login_required

bp = Blueprint("users", __name__)  # registered in create_app() in app/__init__.py

REGISTER_FIELDS = ("username", "email", "password")  # a tuple keeps the order, so errors are predictable
LOGIN_FIELDS = ("email", "password") # this checks the login
PROFILE_FIELDS = ("username", "bio")  # the only two things a user can change about themselves
MAX_SQLITE_INTEGER = 2**63 - 1  # SQLite crashes on a bigger id, so we treat it as "not found"
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")  # something@something.something, no spaces


@bp.post("/auth/register")
def register():
    data = request.get_json()

    # 400: can we read it?
    reject_unknown_fields(data, REGISTER_FIELDS)  # e.g. "role" gives 400
    require_fields(data, REGISTER_FIELDS)  # this checks if each field is THERE

    for name in REGISTER_FIELDS:  # this checks if each value is TEXT
        if not isinstance(data[name], str):  # looks up what the client sent for this field
            raise ApiError(400, f"{name} must be a string", name)

    username = data["username"].strip()  # remove surrounding spaces, so "   " becomes "" and gives 422
    email = data["email"].strip().lower()  # so PIXEL@example.com and pixel@example.com count as the same email
    password = data["password"]

    # 422: does each value follow the rules?
    if not 1 <= len(username) <= 30:
        raise ApiError(422, "username must be between 1 and 30 characters", "username")

    if len(email) > 254 or not EMAIL_PATTERN.match(email):
        raise ApiError(422, "email is not a valid email address", "email")

    if len(password) < 8:
        raise ApiError(422, "password must be at least 8 characters", "password")

    # 409: does it clash with what's already there? is it taken?
    if db.session.scalar(db.select(User).filter_by(email=email)):
        raise ApiError(409, "email is already registered", "email")

    if db.session.scalar(db.select(User).filter_by(username=username)):
        raise ApiError(409, "username is already taken", "username")

    user = User(username=username, email=email, password_hash=generate_password_hash(password))  # role & created_at come from the database defaults
    db.session.add(user)  # put the new user in the draft area

    try:
        db.session.commit()  # save the draft area to the database, permanently
    except IntegrityError:  # 2 people signed up with the same email at the same instant
        db.session.rollback()  # throw the draft away
        raise ApiError(409, "email or username is already in use")

    return user.to_dict(), 201  # to_dict never includes email or password_hash

@bp.post("/auth/login")
def login():
    data = request.get_json()

    # 400: can we read it?
    reject_unknown_fields(data, LOGIN_FIELDS)
    require_fields(data, LOGIN_FIELDS)

    for name in LOGIN_FIELDS:
        if not isinstance(data[name], str):
            raise ApiError(400, f"{name} must be a string", name)

    email = data["email"].strip().lower()  # same clean up as register
    password = data["password"]     # never stripped

    # 401: same answer for an unknown email and a wrong password
    user = db.session.scalar(db.select(User).filter_by(email=email))
    if user is None or not check_password_hash(user.password_hash, password):
        raise ApiError(401, "incorrect email or password")

    return { # no code is given, so flask sends 200 (since nothing new was created)
        "access_token": create_token(user),
        "token_type": "Bearer",
        "expires_in": int(TOKEN_LIFETIME.total_seconds()),  # 3600
        "user_id": user.id,
    }


def find_user(user_id):
    """Turn the id from the URL into a User, or raise 400 (not a number) or 404 (nobody has it)."""
    try:
        user_id = int(user_id)  # the URL gives us text, e.g. "7"
    except ValueError:  # e.g. /users/abc
        raise ApiError(400, "id must be an integer", "id") from None

    user = db.session.get(User, user_id) if abs(user_id) <= MAX_SQLITE_INTEGER else None  # look up by primary key
    if user is None:
        raise ApiError(404, "user not found", "id")
    return user


@bp.get("/users/<user_id>")  # no login_required: profiles are public
def get_profile(user_id):
    """Show a user's public profile. to_dict leaves out the email and password hash."""
    return find_user(user_id).to_dict()


@bp.patch("/users/<user_id>")
@login_required  # 401 first, before we look at anything else
def update_profile(user_id):
    """Change your own username, bio or both. PATCH = only the fields you send are changed."""
    data = request.get_json()

    # 400: can we read it?
    # role is let through here so it can get its own 403 below, instead of "unknown field"
    reject_unknown_fields(data, PROFILE_FIELDS + ("role",))
    if not data:  # {} is valid JSON but asks for nothing
        raise ApiError(400, "username or bio is required")

    if "username" in data and not isinstance(data["username"], str):
        raise ApiError(400, "username must be a string", "username")
    if "bio" in data and not isinstance(data["bio"], (str, type(None))):  # null is allowed: it clears the bio
        raise ApiError(400, "bio must be a string or null", "bio")

    # 422: does each value follow the rules?
    changes = {}  # the cleaned values, saved only if every check below passes
    if "username" in data:
        changes["username"] = data["username"].strip()  # same clean up and rule as register
        if not 1 <= len(changes["username"]) <= 30:
            raise ApiError(422, "username must be between 1 and 30 characters", "username")
    if "bio" in data:
        changes["bio"] = (data["bio"] or "").strip() or None  # a blank bio is stored as NULL, like a new account
        if changes["bio"] and len(changes["bio"]) > 500:
            raise ApiError(422, "bio must be 500 characters or fewer", "bio")

    # 404, then 403: does the profile exist, and is it yours?
    user = find_user(user_id)
    check_owner(user.id, "you can only edit your own profile")
    if "role" in data:  # even the owner can't promote themselves to maintainer
        raise ApiError(403, "role cannot be changed through the API", "role")

    # 409: does someone ELSE have this username? (sending your own current name is fine)
    if "username" in changes and db.session.scalar(
        db.select(User).where(User.username == changes["username"], User.id != user.id)
    ):
        raise ApiError(409, "username is already taken", "username")

    for name, value in changes.items():
        setattr(user, name, value)  # same as user.bio = value, but the field name is in a variable

    try:
        db.session.commit()  # SQLAlchemy writes one UPDATE with only the changed columns
    except IntegrityError:  # someone took the username between our check and our save
        db.session.rollback()
        raise ApiError(409, "username is already taken", "username")

    return user.to_dict()  # 200, with the profile as it is now
