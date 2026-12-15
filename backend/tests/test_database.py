"""Phase 1 checks: migrations work, bad data is rejected, the app user is limited."""

import uuid

import pytest
from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.exc import DBAPIError

from app.core.config import ENV_FILE


class DatabaseTestSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    test_database_url: SecretStr
    test_migration_database_url: SecretStr


@pytest.fixture(scope="module")
def settings():
    settings = DatabaseTestSettings()
    for url in (settings.test_database_url, settings.test_migration_database_url):
        # These tests delete all tables, so never run them on a real database.
        assert make_url(url.get_secret_value()).database.endswith("_test")
    return settings


@pytest.fixture(scope="module")
def alembic_config(settings):
    config = Config(str(ENV_FILE.parent / "alembic.ini"))
    url = settings.test_migration_database_url.get_secret_value()
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    return config


@pytest.fixture
def db(settings, alembic_config):
    """A connection as the app user. Everything is rolled back afterwards."""
    engine = create_engine(settings.test_database_url.get_secret_value())
    with engine.connect() as connection:
        yield connection
        connection.rollback()
    engine.dispose()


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
