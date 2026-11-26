"""SQLite constraint checks that bypass HTTP and ORM validation."""

from datetime import datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.extensions import db


INSERT = text(
    "INSERT INTO friendships "
    "(user_low_id, user_high_id, requested_by, status, created_at) "
    "VALUES (:user_low_id, :user_high_id, :requested_by, :status, :created_at)"
)


def direct_insert(**overrides):
    values = {
        "user_low_id": 2,
        "user_high_id": 7,
        "requested_by": 7,
        "status": "pending",
        "created_at": "2026-11-17 10:00:00",
    }
    values.update(overrides)
    db.session.execute(INSERT, values)
    db.session.commit()


@pytest.mark.parametrize("requested_by", [2, 7])
@pytest.mark.parametrize("status", ["pending", "accepted"])
def test_direct_sql_accepts_either_sender_and_both_valid_statuses(app, requested_by, status):
    direct_insert(requested_by=requested_by, status=status)
    row = db.session.execute(text("SELECT * FROM friendships")).mappings().one()
    assert (row["user_low_id"], row["user_high_id"], row["requested_by"], row["status"]) == (2, 7, requested_by, status)


@pytest.mark.parametrize("column", ["user_low_id", "user_high_id", "requested_by", "status", "created_at"])
def test_required_columns_reject_explicit_null(app, friendship_snapshot, column):
    with pytest.raises(IntegrityError, match="NOT NULL constraint failed"):
        direct_insert(**{column: None})
    db.session.rollback()
    assert friendship_snapshot() == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"user_low_id": 7, "user_high_id": 7},
        {"user_low_id": 7, "user_high_id": 2},
        {"requested_by": 6},
        {"status": "declined"},
        {"status": "ACCEPTED"},
        {"status": ""},
    ],
    ids=["self-pair", "reversed-pair", "sender-not-in-pair", "unknown-status", "case-sensitive-status", "empty-status"],
)
def test_check_constraints_reject_invalid_rows(app, friendship_snapshot, overrides):
    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
        direct_insert(**overrides)
    db.session.rollback()
    assert friendship_snapshot() == []


def test_unique_pair_rejects_second_request_from_other_side(friendship, friendship_snapshot):
    friendship(requested_by=7, status="pending")
    before = friendship_snapshot()
    with pytest.raises(IntegrityError, match="UNIQUE constraint failed"):
        direct_insert(requested_by=2, status="accepted")
    db.session.rollback()
    assert friendship_snapshot() == before


@pytest.mark.parametrize(
    "overrides",
    [
        {"user_low_id": 3},  # 3 is missing; ordering and sender checks still pass.
        {"user_high_id": 99999, "requested_by": 2},
    ],
    ids=["missing-low-user", "missing-high-user"],
)
def test_foreign_keys_reject_missing_participants(app, friendship_snapshot, overrides):
    assert db.session.scalar(text("PRAGMA foreign_keys")) == 1
    with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
        direct_insert(**overrides)
    db.session.rollback()
    assert friendship_snapshot() == []


def test_all_three_user_references_have_restrict_delete_action(app):
    # requested_by is also constrained to the pair, so inspect its FK directly:
    # an invalid sender may hit the membership CHECK before SQLite checks its FK.
    rows = db.session.execute(text("PRAGMA foreign_key_list(friendships)")).mappings()
    references = {
        row["from"]: (row["table"], row["to"], row["on_delete"])
        for row in rows
    }
    assert references == {
        "user_low_id": ("users", "id", "RESTRICT"),
        "user_high_id": ("users", "id", "RESTRICT"),
        "requested_by": ("users", "id", "RESTRICT"),
    }


@pytest.mark.parametrize("user_id", [2, 7])
def test_restrict_prevents_deleting_either_participant(friendship, friendship_snapshot, user_id):
    friendship()
    before = friendship_snapshot()
    with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
        db.session.execute(text("DELETE FROM users WHERE id = :id"), {"id": user_id})
        db.session.commit()
    db.session.rollback()
    assert friendship_snapshot() == before
    assert db.session.scalar(text("SELECT count(*) FROM users WHERE id = :id"), {"id": user_id}) == 1


def test_database_generates_primary_key_and_timestamp(app):
    db.session.execute(
        text(
            "INSERT INTO friendships (user_low_id, user_high_id, requested_by, status) "
            "VALUES (2, 7, 7, 'pending')"
        )
    )
    db.session.commit()
    row = db.session.execute(text("SELECT id, created_at FROM friendships")).one()
    assert isinstance(row.id, int)
    assert row.id > 0
    assert isinstance(datetime.fromisoformat(row.created_at), datetime)
