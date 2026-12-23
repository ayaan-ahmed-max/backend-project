
"""Haarisah: catalogue maintenance database models."""

from app.extensions import db


# Reference table containing the supported gaming platforms.
class Platform(db.Model):
    __tablename__ = "platforms"

    id = db.Column(db.Integer, primary_key=True)
    # Names are mandatory and unique to prevent duplicate platforms.
    name = db.Column(db.String(100), unique=True, nullable=False)

    __table_args__ = (
        db.CheckConstraint(
            # Reject empty and whitespace-only platform names.
            "length(trim(name)) >= 1",
            name="ck_platforms_name_min_length"
        ),
        db.CheckConstraint(
            # SQLite does not enforce VARCHAR lengths automatically.
            "length(name) <= 100",
            name="ck_platforms_name_length"
        ),
    )
    


# Junction table implementing the many-to-many game-platform relationship.
class GamePlatform(db.Model):
    __tablename__ = "game_platforms"

    # game_id and platform_id together form the composite primary key.
    game_id = db.Column(
        db.Integer,
        # Removing a game automatically removes its platform associations.
        db.ForeignKey("games.id", ondelete="CASCADE"),
        primary_key=True
    )

    platform_id = db.Column(
        db.Integer,
        # Prevent deletion of a platform while games reference it.
        db.ForeignKey("platforms.id", ondelete="RESTRICT"),
        primary_key=True
    )

    # Dates belong to individual associations because platforms may launch separately.
    # Null represents an unknown release date.
    release_date = db.Column(db.Date)

    __table_args__ = (
        # Supports lookups by platform, which is not the leading primary-key column.
        db.Index("ix_game_platforms_platform_id", "platform_id"),
    )


# Audit table recording actual catalogue modifications.
class CatalogueChange(db.Model):
    __tablename__ = "catalogue_changes"

    id = db.Column(db.Integer, primary_key=True)

    game_id = db.Column(
        db.Integer,
        # Preserve historical records even after the referenced game is deleted.
        db.ForeignKey("games.id", ondelete="SET NULL"),
        nullable=True
    )

    maintainer_id = db.Column(
        db.Integer,
        # Preserve attribution by preventing deletion of referenced maintainers.
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False
    )

    field = db.Column(db.String(100), nullable=False)
    # Nullable text stores previous and replacement values, including unknown values.
    old_value = db.Column(db.Text)
    new_value = db.Column(db.Text)

    changed_at = db.Column(
        db.DateTime,
        nullable=False,
        # Let the database generate a consistent timestamp when inserting history.
        server_default=db.func.current_timestamp()
    )

    __table_args__ = (
        db.CheckConstraint(
            "length(field) <= 100",
            name="ck_catalogue_changes_field_length"
        ),
    )


