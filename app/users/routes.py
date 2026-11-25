"""Ayaan: users, auth and profiles (routes)."""

import re  # regular expressions, for the email pattern

from flask import Blueprint, request
from sqlalchemy.exc import IntegrityError  # what the database raises when it refuses a write
from werkzeug.security import check_password_hash, generate_password_hash  # one-way password scrambler

from app.errors import ApiError, reject_unknown_fields, require_fields
from app.extensions import db
from app.users.models import User
from app.auth import TOKEN_LIFETIME, create_token

bp = Blueprint("users", __name__)  # registered in create_app() in app/__init__.py

REGISTER_FIELDS = ("username", "email", "password")  # a tuple keeps the order, so errors are predictable
LOGIN_FIELDS = ("email", "password") # this checks the login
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