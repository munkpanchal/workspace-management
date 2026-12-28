from functools import lru_cache
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import (
    AliasChoices,
    Field,
    PostgresDsn,
    RedisDsn,
    SecretStr,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict


def asyncpg_url(url: str) -> str:
    """Accept the libpq style URL that hosted Postgres consoles hand out (Neon, for example)."""
    parts = urlsplit(url)
    if parts.scheme not in {"postgres", "postgresql", "postgresql+asyncpg"}:
        return url
    query = [
        ("ssl" if k == "sslmode" else k, v)
        for k, v in parse_qsl(parts.query)
        if k != "channel_binding"  # libpq only; asyncpg rejects it
    ]
    return urlunsplit(parts._replace(scheme="postgresql+asyncpg", query=urlencode(query)))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = Field(default="development")
    log_level: str = Field(default="INFO")
    # Runtime role: not a table owner, no BYPASSRLS. Alembic uses MIGRATOR_DATABASE_URL.
    # APP_DATABASE_URL wins: on Vercel, the database integration owns DATABASE_URL and fills it
    # with the owner role.
    database_url: PostgresDsn = Field(
        validation_alias=AliasChoices("app_database_url", "database_url")
    )
    migrator_database_url: PostgresDsn | None = None
    redis_url: RedisDsn
    # True behind a transaction-mode pooler (Supabase port 6543), which cannot keep prepared
    # statements between transactions.
    db_transaction_pooler: bool = False
    db_connect_attempts: int = Field(default=10, ge=1)
    db_connect_backoff_seconds: float = Field(default=1.0, gt=0)

    jwt_secret: str = Field(min_length=32)
    access_token_ttl_minutes: int = Field(default=15, ge=1)
    refresh_token_ttl_days: int = Field(default=30, ge=1)
    invitation_ttl_days: int = Field(default=7, ge=1)
    cookie_secure: bool = True
    # Comma separated origins allowed to call refresh and logout (the SPA origin).
    allowed_origins: str = "http://localhost:5173"

    # Rate limits: (max attempts, window seconds).
    rl_login_ip: tuple[int, int] = (30, 600)
    rl_login_email: tuple[int, int] = (10, 600)
    rl_signup_ip: tuple[int, int] = (10, 3600)
    rl_signup_email: tuple[int, int] = (3, 3600)
    rl_refresh_ip: tuple[int, int] = (120, 60)
    rl_accept_ip: tuple[int, int] = (20, 3600)
    rl_invite_user: tuple[int, int] = (30, 3600)
    # Per user. Exports scan a whole table, sends mail, PDF links hit storage.
    rl_export_user: tuple[int, int] = (20, 3600)
    rl_send_user: tuple[int, int] = (60, 3600)
    rl_pdf_user: tuple[int, int] = (120, 60)

    # Files (invoice PDFs, logos). "local" writes under storage_local_dir and signs its own
    # short-lived download URLs; "s3" uses any S3-compatible endpoint (AWS, MinIO, R2); "blob" a
    # private Vercel Blob store, authenticated by BLOB_READ_WRITE_TOKEN.
    storage_backend: Literal["local", "s3", "blob"] = "local"
    storage_local_dir: str = "./.storage"
    s3_bucket: str | None = None
    s3_endpoint_url: str | None = None
    s3_region: str = "ap-south-1"
    s3_access_key: SecretStr | None = None
    s3_secret_key: SecretStr | None = None
    download_url_ttl_seconds: int = Field(default=300, ge=30, le=3600)

    # Background work. "celery" needs a worker and beat. "inline" runs jobs inside the request and
    # relies on an external scheduler calling /api/v1/cron/* with CRON_SECRET.
    task_backend: Literal["celery", "inline"] = "celery"
    cron_secret: SecretStr | None = Field(default=None, min_length=16)

    # Outgoing mail. Empty smtp_host means mail is not configured and sending returns 503.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    smtp_starttls: bool = True
    mail_from: str = "invoices@localhost"

    @field_validator("database_url", "migrator_database_url", mode="before")
    @classmethod
    def _driver(cls, value: object) -> object:
        return asyncpg_url(value) if isinstance(value, str) else value

    @model_validator(mode="after")
    def _production_is_strict(self) -> "Settings":
        """Refuse to boot a production process with development shortcuts left in."""
        if self.env != "production":
            return self
        problems = []
        if not self.cookie_secure:
            problems.append("COOKIE_SECURE must be true")
        if "CHANGE_ME" in self.jwt_secret:
            problems.append("JWT_SECRET still holds the placeholder")
        if any(not o.startswith("https://") for o in self.origins) or not self.origins:
            problems.append("ALLOWED_ORIGINS must be https origins")
        if problems:
            raise ValueError("; ".join(problems))
        return self

    @property
    def origins(self) -> frozenset[str]:
        return frozenset(o.strip() for o in self.allowed_origins.split(",") if o.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()  # values come from the environment
