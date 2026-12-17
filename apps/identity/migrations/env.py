import asyncio
import os

from alembic import context
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from niroo_identity import models
from niroo_identity.models import SCHEMA

config = context.config
target_metadata = models.Base.metadata


def _url() -> str:
    return (
        os.environ.get("NIROO_IDENTITY_DATABASE_URL")
        or config.get_main_option("sqlalchemy.url")
        or ""
    )


def _configure(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_schemas=True,
        version_table_schema=SCHEMA,
        compare_type=True,
        include_name=lambda name, type_, _: type_ != "schema" or name == SCHEMA,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async() -> None:
    engine = create_async_engine(_url())
    async with engine.connect() as connection:
        await connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
        await connection.commit()
        await connection.run_sync(_configure)
    await engine.dispose()


if context.is_offline_mode():
    context.configure(
        url=_url(), target_metadata=target_metadata, literal_binds=True, version_table_schema=SCHEMA
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(run_async())
