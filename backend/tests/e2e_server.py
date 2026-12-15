"""The backend for the frontend's end-to-end test. Uses todo_test, never your real data."""

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import make_url

from app.application import create_app
from app.core.config import ENV_FILE, Settings
from app.core.logging import configure_logging
from tests.conftest import DatabaseTestSettings


def main() -> None:
    test = DatabaseTestSettings()
    for url in (test.test_database_url, test.test_migration_database_url):
        assert make_url(url.get_secret_value()).database.endswith("_test")

    alembic_config = Config(str(ENV_FILE.parent / "alembic.ini"))
    migration_url = test.test_migration_database_url.get_secret_value()
    alembic_config.set_main_option("sqlalchemy.url", migration_url.replace("%", "%%"))
    command.upgrade(alembic_config, "head")

    # PORT and ALLOWED_ORIGINS come from the environment, set by Playwright.
    settings = Settings(database_url=test.test_database_url)
    configure_logging("WARNING")
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, log_config=None)


if __name__ == "__main__":
    main()
