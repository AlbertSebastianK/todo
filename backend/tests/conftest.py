"""Shared test setup. Everything runs against the todo_test database."""

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, make_url
from sqlalchemy.orm import sessionmaker

from app.application import create_app
from app.core.config import ENV_FILE, Settings

ORIGIN = "http://localhost:5173"


class DatabaseTestSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)

    test_database_url: SecretStr
    test_migration_database_url: SecretStr


@pytest.fixture(scope="session")
def settings():
    settings = DatabaseTestSettings()
    for url in (settings.test_database_url, settings.test_migration_database_url):
        # These tests delete all tables, so never run them on a real database.
        assert make_url(url.get_secret_value()).database.endswith("_test")
    return settings


@pytest.fixture(scope="session")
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
        transaction = connection.begin()
        yield connection
        transaction.rollback()
    engine.dispose()


@pytest.fixture
def app_settings(settings):
    # Fixed values, so tests do not depend on what is in your .env.
    return Settings(
        _env_file=None,
        database_url=settings.test_database_url,
        app_env="development",
        host="127.0.0.1",
        port=8000,
        log_level="INFO",
        allowed_origins=ORIGIN,
        trusted_proxy_ips="127.0.0.1",
        cookie_secure=False,
        session_ttl_days=7,
        auth_rate_limit_attempts=100,
        auth_rate_limit_window_seconds=60,
        max_body_bytes=2048,
        db_pool_size=1,
        db_max_overflow=0,
        db_pool_timeout_seconds=5,
        db_connect_timeout_seconds=5,
    )


@pytest.fixture
def client(app_settings, db):
    app = create_app(app_settings)
    # Requests use the test connection. Their "commits" are undone after each test.
    app.state.session_factory = sessionmaker(
        db, expire_on_commit=False, join_transaction_mode="create_savepoint"
    )
    with TestClient(app, headers={"Origin": ORIGIN}) as client:
        yield client
