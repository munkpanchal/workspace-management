"""Make one account the platform superadmin, replacing any current one.

    MIGRATOR_DATABASE_URL=... python -m app.set_superadmin EMAIL

The password comes from SUPERADMIN_PASSWORD or a prompt. It is always reset: sign-up does not
verify email addresses, so whoever registered this address first must not inherit the role.
"""

import asyncio
import getpass
import os
import sys
from typing import Annotated

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.core.config import asyncpg_url
from app.core.security import hash_password
from app.schemas.auth import Password


async def set_superadmin(conn: AsyncConnection, email: str, password: str) -> None:
    """Runs in the caller's transaction, on a migrator connection."""
    user_id = (
        await conn.execute(
            text(
                "INSERT INTO users (email, password_hash, full_name) "
                "VALUES (:email, :hash, 'Super Admin') "
                "ON CONFLICT (email) DO UPDATE SET password_hash = excluded.password_hash, "
                "is_active = true, updated_at = now() RETURNING id"
            ),
            {"email": email, "hash": await hash_password(password)},
        )
    ).scalar_one()
    await conn.execute(
        text(
            "UPDATE refresh_tokens SET revoked_at = now() "
            "WHERE user_id = :id AND revoked_at IS NULL"
        ),
        {"id": user_id},
    )
    await conn.execute(
        text(
            "INSERT INTO platform_admin (user_id) VALUES (:id) "
            "ON CONFLICT (singleton) DO UPDATE SET user_id = excluded.user_id, created_at = now()"
        ),
        {"id": user_id},
    )


async def main(email: str, password: str) -> None:
    engine = create_async_engine(asyncpg_url(os.environ["MIGRATOR_DATABASE_URL"]))
    try:
        async with engine.begin() as conn:
            await set_superadmin(conn, email, password)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m app.set_superadmin EMAIL")
    address = sys.argv[1].strip()
    secret = os.environ.get("SUPERADMIN_PASSWORD") or getpass.getpass("Superadmin password: ")
    try:
        TypeAdapter(EmailStr).validate_python(address)
        TypeAdapter(Annotated[str, Password]).validate_python(secret)
    except ValidationError as exc:
        # Messages only: the input is a password.
        sys.exit("; ".join(e["msg"] for e in exc.errors()))
    asyncio.run(main(address, secret))
    print(f"{address} is now the superadmin")
