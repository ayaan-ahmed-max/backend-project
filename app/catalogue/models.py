"""Lakhan: catalogue browse, guides and links (models).
"""

from app.extensions import db 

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
