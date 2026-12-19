from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import settings


def _normalize_database_url(url: str) -> str:
    """
    Normalize common PostgreSQL URLs to the asyncpg SQLAlchemy dialect.
    """
    value = url.strip()

    if value.startswith("postgres://"):
        return value.replace(
            "postgres://",
            "postgresql+asyncpg://",
            1,
        )

    if value.startswith("postgresql://"):
        return value.replace(
            "postgresql://",
            "postgresql+asyncpg://",
            1,
        )

    return value


DATABASE_URL = _normalize_database_url(settings.database_url)

engine = create_async_engine(
    DATABASE_URL,
    echo=settings.debug,
    pool_pre_ping=True,
    pool_size=settings.database_pool_size,
    max_overflow=settings.database_max_overflow,
    pool_timeout=settings.database_pool_timeout_seconds,
    pool_recycle=settings.database_pool_recycle_seconds,
)

SessionFactory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


async def get_session() -> AsyncIterator[AsyncSession]:
    """
    FastAPI dependency yielding one asynchronous database session.

    The dependency rolls back any uncommitted transaction when the
    request ends. Successful commits remain the responsibility of the
    service or repository performing the operation.
    """
    async with SessionFactory() as session:
        try:
            yield session
        except BaseException:
            await session.rollback()
            raise
        finally:
            if session.in_transaction():
                await session.rollback()


async def check_database_connection() -> None:
    """
    Verify database connectivity during application startup.
    """
    from sqlalchemy import text

    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))


async def close_database() -> None:
    """
    Dispose the async engine and release its connection pool.
    """
    await engine.dispose()