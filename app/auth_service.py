from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.security import hash_session_token


class AuthenticationError(Exception):
    pass


class AccountAlreadyExists(AuthenticationError):
    pass


class InvalidCredentials(AuthenticationError):
    pass


class PasswordHasher:
    """
    PBKDF2-HMAC-SHA256 password hashing.

    Stored format:
      pbkdf2_sha256$iterations$salt_hex$digest_hex
    """

    algorithm = "pbkdf2_sha256"
    iterations = 600_000

    @classmethod
    def hash(cls, password: str) -> str:
        if len(password) < 12:
            raise ValueError(
                "Password must contain at least 12 characters."
            )

        salt = secrets.token_bytes(16)

        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            cls.iterations,
        )

        return (
            f"{cls.algorithm}$"
            f"{cls.iterations}$"
            f"{salt.hex()}$"
            f"{digest.hex()}"
        )

    @classmethod
    def verify(cls, password: str, encoded: str) -> bool:
        try:
            algorithm, iterations_text, salt_hex, digest_hex = (
                encoded.split("$", 3)
            )

            if algorithm != cls.algorithm:
                return False

            iterations = int(iterations_text)

            if iterations < 100_000 or iterations > 2_000_000:
                return False

            salt = bytes.fromhex(salt_hex)
            expected = bytes.fromhex(digest_hex)

            actual = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                salt,
                iterations,
            )

            return hmac.compare_digest(actual, expected)

        except (ValueError, TypeError):
            return False


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def normalize_email(email: str) -> str:
        return email.strip().lower()

    async def register(
        self,
        *,
        commit: bool = True,
        email: str,
        password: str,
        display_name: str,
    ) -> dict[str, Any]:
        normalized_email = self.normalize_email(email)
        normalized_name = display_name.strip()

        if not normalized_email or "@" not in normalized_email:
            raise ValueError("A valid email address is required.")

        if not normalized_name:
            raise ValueError("Display name is required.")

        password_hash = PasswordHasher.hash(password)

        try:
            result = await self.session.execute(
                text(
                    """
                    INSERT INTO public.kemet_users (
                        email,
                        password_hash,
                        display_name,
                        created_at,
                        updated_at
                    )
                    VALUES (
                        :email,
                        :password_hash,
                        :display_name,
                        NOW(),
                        NOW()
                    )
                    RETURNING id, email, display_name, created_at
                    """
                ),
                {
                    "email": normalized_email,
                    "password_hash": password_hash,
                    "display_name": normalized_name,
                },
            )

            row = result.mappings().one()

            if commit:
                await self.session.commit()

            return dict(row)

        except IntegrityError as exc:
            await self.session.rollback()

            # Only the email uniqueness index means "this account exists".
            # Any other integrity failure is a real fault and must not be
            # reported to the client as a duplicate email.
            name = getattr(getattr(exc, "orig", None), "constraint_name", None)
            if not name:
                message = str(getattr(exc, "orig", exc))
                if "unique constraint" in message:
                    parts = message.split('"')
                    name = parts[1] if len(parts) > 2 else ""

            if name and "email" in name:
                raise AccountAlreadyExists(
                    "An account with this email already exists."
                ) from exc

            raise

    async def authenticate(
        self,
        *,
        email: str,
        password: str,
    ) -> dict[str, Any]:
        normalized_email = self.normalize_email(email)

        result = await self.session.execute(
            text(
                """
                SELECT
                    id,
                    email,
                    display_name,
                    password_hash,
                    created_at
                FROM public.kemet_users
                WHERE lower(email) = :email
                LIMIT 1
                """
            ),
            {"email": normalized_email},
        )

        row = result.mappings().first()

        if row is None:
            # Run the same expensive verification for an unknown email, so
            # response timing does not reveal which emails have accounts.
            PasswordHasher.verify(password, _DUMMY_PASSWORD_HASH)
            raise InvalidCredentials("Invalid email or password.")

        if not PasswordHasher.verify(password, row["password_hash"]):
            raise InvalidCredentials("Invalid email or password.")

        return {
            "id": row["id"],
            "email": row["email"],
            "display_name": row["display_name"],
            "created_at": row["created_at"],
        }

    async def create_session(
        self,
        *,
        user_id: UUID,
        raw_token: str,
    ) -> datetime:
        token_hash = hash_session_token(raw_token)
        expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=settings.session_ttl_seconds
        )

        await self.session.execute(
            text(
                """
                INSERT INTO public.kemet_sessions (
                    user_id,
                    session_token_hash,
                    expires_at,
                    revoked_at,
                    last_seen_at,
                    created_at
                )
                VALUES (
                    :user_id,
                    :token_hash,
                    :expires_at,
                    NULL,
                    NOW(),
                    NOW()
                )
                """
            ),
            {
                "user_id": user_id,
                "token_hash": token_hash,
                "expires_at": expires_at,
            },
        )

        await self.session.commit()
        return expires_at

    async def revoke_session(self, raw_token: str) -> bool:
        token_hash = hash_session_token(raw_token)

        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_sessions
                SET revoked_at = NOW()
                WHERE session_token_hash = :token_hash
                  AND revoked_at IS NULL
                """
            ),
            {"token_hash": token_hash},
        )

        await self.session.commit()
        return bool(result.rowcount)

    async def get_user(self, user_id: UUID) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                SELECT id, email, display_name, created_at
                FROM public.kemet_users
                WHERE id = :user_id
                LIMIT 1
                """
            ),
            {"user_id": user_id},
        )

        row = result.mappings().first()
        return dict(row) if row else None


# Constant work for the login path when an email has no account: verifying
# against this hash costs the same as verifying a real one.
_DUMMY_PASSWORD_HASH = PasswordHasher.hash("kemet-dummy-password-not-used")
