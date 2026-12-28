import asyncio
import os

from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context
from app.core.config import asyncpg_url

# Migrations run as app_migrator (schema owner), never as app_runtime.
url = asyncpg_url(os.environ["MIGRATOR_DATABASE_URL"])


def _run(connection) -> None:  # type: ignore[no-untyped-def]
    context.configure(connection=connection, target_metadata=None)
    with context.begin_transaction():
        context.run_migrations()


async def main() -> None:
    engine = create_async_engine(url)
    async with engine.connect() as conn:
        await conn.run_sync(_run)
    await engine.dispose()


asyncio.run(main())
