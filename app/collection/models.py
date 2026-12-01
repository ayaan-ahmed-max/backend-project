"""Lee: personal collections (models).

Define this slice's tables here, e.g.:

    from app.extensions import db

    class Thing(db.Model):
        __tablename__ = "things"
        id = db.Column(db.Integer, primary_key=True)
"""

from app.extensions import db  # noqa: F401  (used by the models you add)

class CollectionEntry(db.Model):
    __tablename__ = "collection_entries"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    game_id = db.Column(db.Integer, db.ForeignKey("games.id", ondelete="RESTRICT"), nullable=False)
    status = db.Column(db.String(6), nullable=False)
    added_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    updated_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now(), onupdate=db.func.now())

    __table_args__ = (
        db.UniqueConstraint("user_id", "game_id", name="uq_collection_entries_user_game"),
        db.CheckConstraint("status IN ('owned', 'wanted', 'played')", name="ck_collection_entries_status"),
    )