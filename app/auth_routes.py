from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth_service import (
    AccountAlreadyExists,
    AuthService,
    InvalidCredentials,
)
from app.config import settings
from app.db import get_session
from app.security import (
    clear_auth_cookies,
    create_csrf_token,
    create_session_token,
    get_current_user,
    require_csrf,
    set_auth_cookies,
    validate_request_origin,
)


router = APIRouter(prefix="/auth", tags=["authentication"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=256)
    display_name: str = Field(min_length=1, max_length=100)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class UserResponse(BaseModel):
    id: str
    email: str
    display_name: str


def _public_user(user: dict[str, Any]) -> dict[str, str]:
    return {
        "id": str(user["id"]),
        "email": user["email"],
        "display_name": user["display_name"],
    }


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
)
async def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    validate_request_origin(request)

    if (settings.signup or "open").strip().lower() == "owner_only":
        existing = (
            await session.execute(
                text("SELECT count(*) FROM public.kemet_users")
            )
        ).scalar_one()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Sign-up is closed on this server.",
            )

    service = AuthService(session)

    raw_token = create_session_token()
    csrf_token = create_csrf_token()

    try:
        # One transaction: the account row and its session are committed
        # together (create_session commits), so a failure cannot leave an
        # account behind with no session.
        user = await service.register(
            commit=False,
            email=str(body.email),
            password=body.password,
            display_name=body.display_name,
        )

        await service.create_session(
            user_id=user["id"],
            raw_token=raw_token,
        )
    except AccountAlreadyExists as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    set_auth_cookies(
        response,
        session_token=raw_token,
        csrf_token=csrf_token,
    )

    return {
        "user": _public_user(user),
        "authenticated": True,
    }


@router.post("/login")
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    validate_request_origin(request)

    service = AuthService(session)

    try:
        user = await service.authenticate(
            email=str(body.email),
            password=body.password,
        )
    except InvalidCredentials as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    raw_token = create_session_token()
    csrf_token = create_csrf_token()

    await service.create_session(
        user_id=user["id"],
        raw_token=raw_token,
    )

    set_auth_cookies(
        response,
        session_token=raw_token,
        csrf_token=csrf_token,
    )

    return {
        "user": _public_user(user),
        "authenticated": True,
    }


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    _: None = Depends(require_csrf),
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    raw_token = request.cookies.get(settings.session_cookie_name)

    if raw_token:
        await AuthService(session).revoke_session(raw_token)

    clear_auth_cookies(response)

    return {"authenticated": False}


@router.get("/me")
async def me(
    current_user: Any = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    user = await AuthService(session).get_user(current_user.id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account no longer exists.",
        )

    return {
        "user": _public_user(user),
        "authenticated": True,
    }