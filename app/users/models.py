"""Ayaan: users, auth and profiles (models).

Define this slice's tables here, e.g.:

    from app.extensions import db

    class Thing(db.Model):
        __tablename__ = "things"
        id = db.Column(db.Integer, primary_key=True)
"""

from app.extensions import db  # the one shared database object


class User(db.Model):  # one class = one table
    __tablename__ = "users"  # the table's name in the database
    __table_args__ = (  # rules for the whole table; SQLite ignores VARCHAR lengths, so CHECKs enforce them
        db.CheckConstraint("length(username) BETWEEN 1 AND 30", name="ck_users_username_length"),
        db.CheckConstraint("length(email) <= 254", name="ck_users_email_length"),
        db.CheckConstraint("role IN ('player', 'maintainer')", name="ck_users_role"),
        db.CheckConstraint("bio IS NULL OR length(bio) <= 500", name="ck_users_bio_length"),
    )

    id = db.Column(db.Integer, primary_key=True)  # unique number for each user, set automatically
    username = db.Column(db.String(30), unique=True, nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)  # only the hash, never the real password
    role = db.Column(db.String(10), nullable=False, server_default="player")  # everyone starts as a player
    bio = db.Column(db.String(500))  # optional, so NULL is allowed
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.current_timestamp())  # set by the database

    def to_dict(self):  # what the API is allowed to show about a user
        return {
            "id": self.id,
            "username": self.username,
            "role": self.role,
            "bio": self.bio,
            "created_at": self.created_at.isoformat() + "Z",  # e.g. "2026-11-17T10:30:00Z"
        }