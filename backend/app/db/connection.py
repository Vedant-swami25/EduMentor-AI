import ssl
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("database")


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""


def _is_sqlite(url: str) -> bool:
    return url.startswith("sqlite")


def prepare_asyncpg_connection(raw_url: str) -> tuple[str, dict[str, Any]]:
    """Normalize a Postgres URL (including Neon pooled/direct URLs) for asyncpg.

    - Converts ``postgres://`` or ``postgresql://`` to ``postgresql+asyncpg://``.
    - Strips ``sslmode`` / ``channel_binding`` query params (unsupported by asyncpg)
      and enables verified TLS via ``connect_args['ssl']`` for SSL / Neon hosts.
    - Disables asyncpg's prepared statement cache on Neon ``-pooler`` endpoints
      (PgBouncer transaction mode).
    """
    if _is_sqlite(raw_url):
        return raw_url, {}

    parts = urlsplit(raw_url)
    scheme = parts.scheme.lower()
    if scheme in {"postgres", "postgresql"}:
        scheme = "postgresql+asyncpg"

    query_items = parse_qsl(parts.query, keep_blank_values=True)
    params_lower = {k.lower(): v.lower() for k, v in query_items}
    sslmode = params_lower.get("sslmode") or params_lower.get("ssl")
    filtered_items = [
        (k, v)
        for k, v in query_items
        if k.lower() not in {"sslmode", "ssl", "channel_binding"}
    ]

    normalized_url = urlunsplit(
        (scheme, parts.netloc, parts.path, urlencode(filtered_items), parts.fragment)
    )

    connect_args: dict[str, Any] = {}
    hostname = (parts.hostname or "").lower()
    requires_ssl = (
        sslmode in {"require", "verify-ca", "verify-full", "true", "1"}
        or ".neon.tech" in hostname
    )
    if requires_ssl:
        connect_args["ssl"] = ssl.create_default_context()

    # PgBouncer transaction pooling (Neon -pooler) does not keep prepared statements per session
    if "-pooler" in hostname:
        connect_args["statement_cache_size"] = 0

    return normalized_url, connect_args


class Database:
    """Async SQLAlchemy database connection manager."""

    def __init__(self) -> None:
        self._engine: AsyncEngine | None = None
        self._session_factory: async_sessionmaker[AsyncSession] | None = None

    @property
    def is_connected(self) -> bool:
        return self._engine is not None and self._session_factory is not None

    def connect(self, database_url: str | None = None) -> None:
        """Create the database engine and session factory if configured."""
        url = database_url or settings.DATABASE_URL
        if not url:
            logger.warning("database_not_configured", status="NOT_CONFIGURED")
            return

        if _is_sqlite(url):
            self._engine = create_async_engine(
                url,
                echo=False,
                poolclass=NullPool,
            )
            safe_target = "sqlite"
            pooled = False
            ssl_enabled = False
        else:
            normalized_url, connect_args = prepare_asyncpg_connection(url)
            self._engine = create_async_engine(
                normalized_url,
                echo=False,
                pool_pre_ping=True,
                pool_size=5,
                max_overflow=10,
                pool_recycle=300,
                connect_args=connect_args,
            )
            parsed = urlsplit(normalized_url)
            safe_target = f"{parsed.hostname or 'unknown'}{parsed.path}"
            pooled = "-pooler" in (parsed.hostname or "").lower()
            ssl_enabled = "ssl" in connect_args

        self._session_factory = async_sessionmaker(
            self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        logger.info(
            "database_connected",
            target=safe_target,
            pooled=pooled,
            ssl=ssl_enabled,
        )

    async def disconnect(self) -> None:
        """Properly dispose of the database engine."""
        if self._engine is not None:
            await self._engine.dispose()
            self._engine = None
            self._session_factory = None
            logger.info("database_disconnected")

    @property
    def engine(self) -> AsyncEngine:
        if self._engine is None:
            raise RuntimeError("Database is not configured or not connected.")
        return self._engine

    @property
    def session_factory(self) -> async_sessionmaker[AsyncSession]:
        if self._session_factory is None:
            raise RuntimeError("Database is not configured or not connected.")
        return self._session_factory

    @asynccontextmanager
    async def session(self) -> AsyncGenerator[AsyncSession, None]:
        """Yield a transactional database session."""
        async with self.session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise


# Global database instance
db = Database()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency for database session."""
    if not db.is_connected:
        raise RuntimeError(
            "Database is NOT_CONFIGURED. Set DATABASE_URL in .env to enable persistence."
        )
    async with db.session() as session:
        yield session


async def init_db() -> None:
    """Initialize database connection cleanly without crashing unconfigured apps."""
    db.connect()


async def close_db() -> None:
    """Close database connection cleanly."""
    await db.disconnect()
