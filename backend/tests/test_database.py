"""Phase 1 checks: migrations work, bad data is rejected, the app user is limited."""

import uuid

import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError


def test_migrations_can_be_reversed_and_match_models(alembic_config):
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    command.check(alembic_config)


HASH = "$argon2id$placeholder"
INSERT_USER = text("INSERT INTO users (username, password_hash) VALUES (:u, :p) RETURNING id")
INSERT_TODO = text(
    "INSERT INTO todos (id, user_id, description, due_at) VALUES (:id, :user, :d, :due)"
)


def add_todo(db, description="buy milk", due="2026-12-20T10:00:00+05:30", user=None):
    user = user or db.execute(INSERT_USER, {"u": "alice", "p": HASH}).scalar_one()
    db.execute(INSERT_TODO, {"id": uuid.uuid4(), "user": user, "d": description, "due": due})


def test_valid_data_is_accepted(db):
    add_todo(db)


@pytest.mark.parametrize(
    "bad",
    [
        {"description": ""},
        {"description": " \t\n "},
        {"description": "x" * 501},
        {"description": None},
        {"due": None},
        {"due": "infinity"},
        {"due": "1500-01-01T00:00:00+00:00"},
        {"due": "5000-01-01T00:00:00+00:00"},
        {"user": uuid.uuid4()},
    ],
)
def test_bad_todo_is_rejected(db, bad):
    with pytest.raises(DBAPIError):
        add_todo(db, **bad)


@pytest.mark.parametrize(
    ("username", "password_hash"),
    [("ab", HASH), ("Alice", HASH), ("a b c", HASH), ("alice", "plain-password")],
)
def test_bad_user_is_rejected(db, username, password_hash):
    with pytest.raises(DBAPIError):
        db.execute(INSERT_USER, {"u": username, "p": password_hash})


@pytest.mark.parametrize(
    "statement",
    [
        "DROP TABLE todos",
        "DELETE FROM todos",
        "TRUNCATE todos",
        "DELETE FROM users",
        "ALTER TABLE todos ADD COLUMN extra text",
        "CREATE TABLE extra (id int)",
    ],
)
def test_app_user_cannot_do_dangerous_things(db, statement):
    with pytest.raises(DBAPIError, match="permission denied|must be owner"):
        db.execute(text(statement))
