import asyncio
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

# Add the backend directory to Python path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.config import settings  # noqa: E402
from app.db.connection import Base, prepare_asyncpg_connection  # noqa: E402
from app.db.models import *  # noqa: E402, F403, F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_migration_url() -> str:
    """Prefer direct/unpooled connection for Alembic migrations (Neon best practice)."""
    url = settings.DATABASE_URL_UNPOOLED or settings.DATABASE_URL
    if not url:
        raise RuntimeError(
            "Neither DATABASE_URL_UNPOOLED nor DATABASE_URL is configured for Alembic."
        )
    return url


def run_migrations_offline() -> None:
    raw_url = settings.DATABASE_URL_UNPOOLED or settings.DATABASE_URL
    if not raw_url:
        raw_url = "postgresql+asyncpg://postgres:postgres@localhost:5432/edumentorai"
    normalized_url, _ = prepare_asyncpg_connection(raw_url)
    context.configure(
        url=normalized_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    raw_url = get_migration_url()
    normalized_url, connect_args = prepare_asyncpg_connection(raw_url)
    connectable = create_async_engine(
        normalized_url,
        poolclass=pool.NullPool,
        connect_args=connect_args,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
