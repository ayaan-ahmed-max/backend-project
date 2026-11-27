"""Hussain Mansour: the friendship table for the Friday MVP."""

from app.extensions import db


class Friendship(db.Model):
    """One row per unordered pair; requested_by records which user sent it."""

    __tablename__ = "friendships"
    __table_args__ = (
        # The same pair cannot be inserted again, even in the opposite direction.
        db.UniqueConstraint(
            "user_low_id", "user_high_id", name="uq_friendships_pair"
        ),
        # Ordered IDs also make a friendship with yourself impossible.
        db.CheckConstraint(
            "user_low_id < user_high_id", name="ck_friendships_ordered_pair"
        ),
        # The sender must be one of the two users, and the status is restricted.
        db.CheckConstraint(
            "requested_by IN (user_low_id, user_high_id)",
            name="ck_friendships_requested_by",
        ),
        db.CheckConstraint(
            "status IN ('pending', 'accepted')", name="ck_friendships_status"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_low_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    user_high_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    requested_by = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    status = db.Column(db.String(8), nullable=False)
    created_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )

    def to_dict(self):
        """Return the agreed response; SQLite CURRENT_TIMESTAMP is in UTC."""
        return {
            "id": self.id,
            "user_low_id": self.user_low_id,
            "user_high_id": self.user_high_id,
            "requested_by": self.requested_by,
            "status": self.status,
            "created_at": self.created_at.isoformat() + "Z",
        }
