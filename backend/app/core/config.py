from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"

# hide_input_in_errors: a configuration error must never print a password.
_CONFIG = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)


class MigrationSettings(BaseSettings):
    """Settings needed by Alembic only."""

    model_config = _CONFIG

    migration_database_url: SecretStr


class Settings(BaseSettings):
    """Settings of the running backend. All are required: see .env.example."""

    model_config = _CONFIG

    database_url: SecretStr
    app_env: Literal["development", "production"]
    host: str = Field(min_length=1)
    port: int = Field(ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"]
    allowed_origins: str = Field(min_length=1)
    # Addresses whose X-Forwarded-For header is believed: the reverse proxy (Nginx).
    trusted_proxy_ips: str = Field(min_length=1)
    cookie_secure: bool
    session_ttl_days: int = Field(ge=1, le=90)
    auth_rate_limit_attempts: int = Field(ge=1)
    auth_rate_limit_window_seconds: int = Field(ge=1)
    max_body_bytes: int = Field(ge=1024)
    db_pool_size: int = Field(ge=1)
    db_max_overflow: int = Field(ge=0)
    db_pool_timeout_seconds: int = Field(ge=1)
    db_connect_timeout_seconds: int = Field(ge=1)

    @property
    def origins(self) -> frozenset[str]:
        return frozenset(o.strip() for o in self.allowed_origins.split(",") if o.strip())
