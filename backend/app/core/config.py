from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class MigrationSettings(BaseSettings):
    """Settings needed by Alembic only."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    migration_database_url: SecretStr
