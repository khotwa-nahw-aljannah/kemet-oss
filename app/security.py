from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_session


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session_token() -> str:
    return secrets.token_urlsafe(48)


def create_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def constant_time_equal(left: str, right: str) -> bool:
    return hmac.compare_digest(
        left.encode("utf-8"),
        right.encode("utf-8"),
    )


def set_auth_cookies(
    response: Any,
    *,
    session_token: str,
    csrf_token: str,
) -> None:
    common = {
        "secure": settings.session_secure,
        "samesite": settings.session_samesite,
        "path": "/",
    }

    response.set_cookie(
        key=settings.session_cookie_name,
        value=session_token,
        httponly=True,
        max_age=settings.session_ttl_seconds,
        **common,
    )

    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        max_age=settings.session_ttl_seconds,
        **common,
    )


def clear_auth_cookies(response: Any) -> None:
    common = {
        "secure": settings.session_secure,
        "samesite": settings.session_samesite,
        "path": "/",
    }

    response.delete_cookie(
        key=settings.session_cookie_name,
        httponly=True,
        **common,
    )

    response.delete_cookie(
        key=settings.csrf_cookie_name,
        httponly=False,
        **common,
    )


def validate_request_origin(request: Request) -> None:
    origin = request.headers.get("origin")

    if not origin:
        return

    # A browser sends the page's own origin on a same-origin POST. Comparing
    # it with the Host header the request actually arrived on lets the app be
    # served on any port or hostname without loosening the guard: a
    # cross-site origin can never match the host being called. Without this,
    # sign-in only worked when the app happened to run on one of the ports
    # listed in KEMET_ALLOWED_ORIGINS.
    host = request.headers.get("host")

    if host and urlsplit(origin).netloc == host:
        return

    allowed = {
        value.rstrip("/")
        for value in settings.allowed_origins
    }

    if origin.rstrip("/") not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin is not allowed.",
        )


async def get_authenticated_session(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    token = request.cookies.get(settings.session_cookie_name)

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    token_hash = hash_session_token(token)

    result = await session.execute(
        text(
            """
            SELECT
                s.user_id,
                s.expires_at,
                s.revoked_at,
                u.id AS authenticated_user_id
            FROM public.kemet_sessions AS s
            JOIN public.kemet_users AS u
              ON u.id = s.user_id
            WHERE s.session_token_hash = :token_hash
            LIMIT 1
            """
        ),
        {"token_hash": token_hash},
    )

    row = result.mappings().first()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid session.",
        )

    if row["revoked_at"] is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked.",
        )

    expires_at = row["expires_at"]

    if expires_at is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has no expiration.",
        )

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired.",
        )

    await session.execute(
        text(
            """
            UPDATE public.kemet_sessions
            SET last_seen_at = NOW()
            WHERE session_token_hash = :token_hash
              AND revoked_at IS NULL
            """
        ),
        {"token_hash": token_hash},
    )

    await session.commit()

    return {
        "user_id": row["authenticated_user_id"],
        "session_token_hash": token_hash,
        "expires_at": expires_at,
    }


async def get_current_user(
    authenticated_session: dict[str, Any] = Depends(
        get_authenticated_session
    ),
) -> Any:
    class AuthenticatedUser:
        def __init__(self, user_id: UUID):
            self.id = user_id
            self.user_id = user_id

    return AuthenticatedUser(authenticated_session["user_id"])


async def require_csrf(
    request: Request,
    authenticated_session: dict[str, Any] = Depends(
        get_authenticated_session
    ),
) -> None:
    validate_request_origin(request)

    cookie_token = request.cookies.get(settings.csrf_cookie_name)
    header_token = request.headers.get(settings.csrf_header_name)

    if not cookie_token or not header_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token required.",
        )

    if not constant_time_equal(cookie_token, header_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid CSRF token.",
        )