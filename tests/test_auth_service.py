"""Registration and login behaviour that the connector tests never touched."""

import uuid

import pytest

from app.auth_service import (
    AccountAlreadyExists,
    AuthService,
    InvalidCredentials,
)


@pytest.fixture
def email():
    return f"user-{uuid.uuid4().hex[:12]}@example.com"


PASSWORD = "correct-horse-battery"


@pytest.mark.asyncio
async def test_register_then_login(db_session_factory, email):
    async with db_session_factory() as session:
        service = AuthService(session)
        user = await service.register(
            email=email,
            password=PASSWORD,
            display_name="Test User",
        )

    assert user["email"] == email

    async with db_session_factory() as session:
        service = AuthService(session)
        authenticated = await service.authenticate(
            email=email,
            password=PASSWORD,
        )

    assert authenticated["id"] == user["id"]


@pytest.mark.asyncio
async def test_duplicate_email_is_reported_as_existing_account(
    db_session_factory,
    email,
):
    async with db_session_factory() as session:
        await AuthService(session).register(
            email=email,
            password=PASSWORD,
            display_name="First",
        )

    async with db_session_factory() as session:
        with pytest.raises(AccountAlreadyExists):
            await AuthService(session).register(
                email=email,
                password=PASSWORD,
                display_name="Second",
            )


@pytest.mark.asyncio
async def test_login_rejects_wrong_password_and_unknown_email(
    db_session_factory,
    email,
):
    async with db_session_factory() as session:
        await AuthService(session).register(
            email=email,
            password=PASSWORD,
            display_name="Test User",
        )

    async with db_session_factory() as session:
        with pytest.raises(InvalidCredentials):
            await AuthService(session).authenticate(
                email=email,
                password="wrong-password-value",
            )

    async with db_session_factory() as session:
        with pytest.raises(InvalidCredentials):
            await AuthService(session).authenticate(
                email=f"missing-{email}",
                password=PASSWORD,
            )
