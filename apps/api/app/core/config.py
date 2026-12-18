from functools import lru_cache

from pydantic import Field, PostgresDsn, RedisDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = Field(default="development")
    log_level: str = Field(default="INFO")
    # Runtime role: not a table owner, no BYPASSRLS. Alembic uses MIGRATOR_DATABASE_URL.
    database_url: PostgresDsn
    migrator_database_url: PostgresDsn | None = None
    redis_url: RedisDsn
    db_connect_attempts: int = Field(default=10, ge=1)
    db_connect_backoff_seconds: float = Field(default=1.0, gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # values come from the environment
