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

    jwt_secret: str = Field(min_length=32)
    access_token_ttl_minutes: int = Field(default=15, ge=1)
    refresh_token_ttl_days: int = Field(default=30, ge=1)
    invitation_ttl_days: int = Field(default=7, ge=1)
    cookie_secure: bool = True
    # Comma separated origins allowed to call refresh and logout (the SPA origin).
    allowed_origins: str = "http://localhost:8080,http://localhost:5173"

    # Rate limits: (max attempts, window seconds).
    rl_login_ip: tuple[int, int] = (30, 600)
    rl_login_email: tuple[int, int] = (10, 600)
    rl_signup_ip: tuple[int, int] = (10, 3600)
    rl_signup_email: tuple[int, int] = (3, 3600)
    rl_refresh_ip: tuple[int, int] = (120, 60)
    rl_accept_ip: tuple[int, int] = (20, 3600)
    rl_invite_user: tuple[int, int] = (30, 3600)

    @property
    def origins(self) -> frozenset[str]:
        return frozenset(o.strip() for o in self.allowed_origins.split(",") if o.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()  # values come from the environment
