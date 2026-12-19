from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import AsyncIterator
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import get_settings
from app.db import SessionFactory


@dataclass(frozen=True)
class AuthenticatedUser:
    id: UUID


async def get_session() -> AsyncIterator[AsyncSession]:
    """
    FastAPI database dependency.

    SessionFactory must be the async_sessionmaker configured by app.db.
    """
    async with SessionFactory() as session:
        try:
            yield session
        finally:
            # A request dependency must not leave an open transaction behind.
            if session.in_transaction():
                await session.rollback()


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail={
            "error": {
                "code": "unauthenticated",
                "message": "A valid KEMET session is required.",
            }
        },
        headers={"WWW-Authenticate": "Session"},
    )


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> AuthenticatedUser:
    """
    Validate the existing opaque KEMET session cookie.

    Expected schema:
      kemet_sessions:
        id, user_id, session_token_hash, expires_at, revoked_at, last_seen_at

      kemet_users:
        id

    The raw session token is never queried or persisted.
    """
    settings = get_settings()
    token = request.cookies.get(settings.session_cookie_name)

    if not token or len(token) > 512:
        raise _unauthorized()

    digest = _token_digest(token)
    now = datetime.now(timezone.utc)

    result = await session.execute(
        text(
            """
            SELECT s.user_id
            FROM kemet_sessions AS s
            JOIN kemet_users AS u
              ON u.id = s.user_id
            WHERE s.session_token_hash = :token_hash
              AND s.revoked_at IS NULL
              AND s.expires_at > :now
            LIMIT 1
            """
        ),
        {
            "token_hash": digest,
            "now": now,
        },
    )

    row = result.first()
    if row is None:
        raise _unauthorized()

    user_id = UUID(str(row[0]))

    # This is a best-effort activity timestamp. The auth check itself remains
    # valid if a deployment elects to omit last_seen_at from its schema.
    try:
        await session.execute(
            text(
                """
                UPDATE kemet_sessions
                SET last_seen_at = :now
                WHERE session_token_hash = :token_hash
                  AND revoked_at IS NULL
                """
            ),
            {
                "now": now,
                "token_hash": digest,
            },
        )
        await session.commit()
    except Exception:
        await session.rollback()
        # Authentication has already succeeded. Do not fail a request only
        # because the optional activity timestamp could not be updated.

    return AuthenticatedUser(id=user_id)