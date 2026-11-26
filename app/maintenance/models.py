
"""Haarisah: catalogue maintenance database models."""

from app.extensions import db


class Platform(db.Model):
    __tablename__ = "platforms"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)

    __table_args__ = (
        db.CheckConstraint(
            "length(trim(name)) >= 1",
            name="ck_platforms_name_min_length"
        ),
        db.CheckConstraint(
            "length(name) <= 100",
            name="ck_platforms_name_length"
        ),
    )
    


class GamePlatform(db.Model):
    __tablename__ = "game_platforms"

    game_id = db.Column(
        db.Integer,
        db.ForeignKey("games.id", ondelete="CASCADE"),
        primary_key=True
    )

    platform_id = db.Column(
        db.Integer,
        db.ForeignKey("platforms.id", ondelete="RESTRICT"),
        primary_key=True
    )

    release_date = db.Column(db.Date)

    __table_args__ = (
        db.Index("ix_game_platforms_platform_id", "platform_id"),
    )


class CatalogueChange(db.Model):
    __tablename__ = "catalogue_changes"

    id = db.Column(db.Integer, primary_key=True)

    game_id = db.Column(
        db.Integer,
        db.ForeignKey("games.id", ondelete="SET NULL"),
        nullable=True
    )

    maintainer_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False
    )

    field = db.Column(db.String(100), nullable=False)
    old_value = db.Column(db.Text)
    new_value = db.Column(db.Text)

    changed_at = db.Column(
        db.DateTime,
        nullable=False,
        server_default=db.func.current_timestamp()
    )

    __table_args__ = (
        db.CheckConstraint(
            "length(field) <= 100",
            name="ck_catalogue_changes_field_length"
        ),
    )


