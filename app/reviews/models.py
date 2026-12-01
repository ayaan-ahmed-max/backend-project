from sqlalchemy import CheckConstraint, Index, UniqueConstraint
from app.extensions import db  # noqa: F401  (used by the models you add)

class Review(db.Model):
    __tablename__ = "reviews"
    id = db.Column(db.Integer, primary_key=True)  # unique id for each review
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False) # who wrote it
    game_id = db.Column(db.Integer, db.ForeignKey("games.id", ondelete="RESTRICT"), nullable=False)  # which game; RESTRICT blocks deleting a reviewed game
    rating = db.Column(db.Integer, nullable=False)  # rating given by the user
    body = db.Column(db.String(2000), nullable=True)  # optional review text
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.current_timestamp())  # when it was written
    updated_at = db.Column(db.DateTime, nullable=False, server_default=db.func.current_timestamp())  # when it was last edited

    __table_args__ = (
    CheckConstraint("rating BETWEEN 1 AND 10", name="ck_reviews_rating_range"),  # 1 to 10 only
    CheckConstraint("typeof(rating) = 'integer'", name="ck_reviews_rating_integer"),  # blocks 7.5
    CheckConstraint("body IS NULL OR length(body) <= 2000", name="ck_reviews_body_length"),  # SQLite ignores the 2000 in String(2000)
    UniqueConstraint("user_id", "game_id", name="uq_reviews_user_game"),  # one review per player per game
    Index("ix_reviews_game_id", "game_id"),  # fast lookups by game
    )