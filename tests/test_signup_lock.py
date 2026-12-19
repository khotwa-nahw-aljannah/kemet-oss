"""KEMET_SIGNUP=owner_only closes /auth/register once an account exists."""

import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException, Response

from app import auth_routes

PASSWORD = "correct-horse-battery"


def body(email):
    return auth_routes.RegisterRequest(
        email=email, password=PASSWORD, display_name="Owner"
    )


@pytest.fixture(autouse=True)
def no_origin_check(monkeypatch):
    monkeypatch.setattr(auth_routes, "validate_request_origin", lambda r: None)


def fake_request():
    return SimpleNamespace(headers={}, url=SimpleNamespace(scheme="https"))



@pytest.mark.asyncio
async def test_owner_only_refuses_when_an_account_exists(
    db_session_factory, monkeypatch
):
    async with db_session_factory() as session:
        await auth_routes.AuthService(session).register(
            email=f"o-{uuid.uuid4().hex[:8]}@example.com",
            password=PASSWORD,
            display_name="Owner",
        )
    monkeypatch.setattr(auth_routes.settings, "signup", "owner_only")
    async with db_session_factory() as session:
        with pytest.raises(HTTPException) as caught:
            await auth_routes.register(
                body(f"x-{uuid.uuid4().hex[:8]}@example.com"),
                fake_request(),
                Response(),
                session,
            )
    assert caught.value.status_code == 403


def test_default_signup_mode_is_open():
    from app.config import Settings

    assert Settings.model_fields["signup"].default == "open"
