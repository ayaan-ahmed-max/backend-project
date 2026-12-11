"""Lakhan: catalogue browse, guides and links (models).
"""

from datetime import datetime
from app.extensions import db
from app.forums.models import to_iso 

class Game(db.Model):
    __tablename__ = "games"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    developer = db.Column(db.String(255), nullable=True)
    publisher = db.Column(db.String(255), nullable=True)

    __table_args__ = (
        db.CheckConstraint("length(trim(title)) >= 1", name="game_title_length_check_min"),
        db.CheckConstraint("length(title) <= 200", name="game_title_length_check_max"),
        db.CheckConstraint(
            "developer IS NULL OR length(developer) <= 255", name="game_developer_length_check"
        ),
        db.CheckConstraint(
            "publisher IS NULL OR length(publisher) <= 255", name="game_publisher_length_check"
        ),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "developer": self.developer,
            "publisher": self.publisher,
        }

    def to_summary_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "developer": self.developer,
            "publisher": self.publisher,
        }

class Genre(db.Model):
    __tablename__ = "genres"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)

    __table_args__ = (
        db.CheckConstraint("length(trim(name)) >= 1", name="genre_name_length_check_min"),
        db.CheckConstraint("length(name) <= 100", name="genre_name_length_check_max"),
    )

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name}

class GameGenre(db.Model):
    __tablename__ = "game_genres"

    game_id = db.Column(db.Integer, db.ForeignKey("games.id", ondelete="CASCADE"), primary_key=True)
    genre_id = db.Column(db.Integer, db.ForeignKey("genres.id", ondelete="RESTRICT"), primary_key=True)

    __table_args__ = (db.Index("ix_game_genres_genre_id", "genre_id"),)

class UserContent(db.Model):
    __tablename__ = "user_content"

    def __init__(self, user_id: int, game_id: int, type: str, title: str,
             body: str | None = None, url: str | None = None,
             id: int | None = None, created_at: datetime | None = None):
        kwargs = dict(id=id, user_id=user_id, game_id=game_id, type=type,
                    title=title, body=body, url=url)
        if created_at is not None:
            kwargs["created_at"] = created_at
        super().__init__(**kwargs)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    game_id = db.Column(db.Integer, db.ForeignKey("games.id", ondelete="RESTRICT"), nullable=False, index=True)
    type = db.Column(db.String(20), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=True)
    url = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.current_timestamp())

    author = db.relationship("User")
    game = db.relationship("Game")

    __table_args__ = (
        db.CheckConstraint("type IN ('guide','screenshot','video')", name="user_content_type_check"),
        db.CheckConstraint("length(trim(title)) >= 1", name="user_content_title_length_check_min"),
        db.CheckConstraint("length(title) <= 200", name="user_content_title_length_check_max"),
        db.CheckConstraint("url IS NULL OR url LIKE 'https://%'", name="user_content_url_check"),
        db.CheckConstraint(
            "(type = 'guide' AND body IS NOT NULL) OR (type IN ('screenshot','video') AND url IS NOT NULL)",
            name="user_content_body_url_check",
        ),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "game_id": self.game_id,
            "user_id": self.user_id,
            "username": self.author.username if self.author else None,
            "type": self.type,
            "title": self.title,
            "body": self.body,
            "url": self.url,
            "created_at": to_iso(self.created_at),
        }