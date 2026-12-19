"""Pagination behaviour of the vault item list."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app.auth_service import AuthService
from app.vault_repository import VaultRepository

PASSWORD = "correct-horse-battery"

ENVELOPE = (
    '{"version": 1, "wrapped_dek": "x", "wrap_nonce": "y", '
    '"ciphertext": "z", "nonce": "n", "kdf": "hkdf"}'
)


@pytest.mark.asyncio
async def test_vault_list_breaks_updated_at_ties_by_id(db_session_factory):
    """
    Items saved in the same instant share updated_at. Ordering on the
    timestamp alone leaves their order undefined, so paging through the
    vault can repeat an item on one page and skip another.
    """
    async with db_session_factory() as session:
        owner = await AuthService(session).register(
            email=f"vault-{uuid.uuid4().hex[:12]}@example.com",
            password=PASSWORD,
            display_name="Vault Owner",
        )

        shared_timestamp = datetime.now(timezone.utc) - timedelta(minutes=5)
        for index in range(5):
            await session.execute(
                text(
                    """
                    INSERT INTO public.kemet_vault_items (
                        owner_id,
                        item_id,
                        encrypted_envelope,
                        created_at,
                        updated_at
                    )
                    VALUES (
                        :owner_id,
                        :item_id,
                        CAST(:envelope AS jsonb),
                        :stamp,
                        :stamp
                    )
                    """
                ),
                {
                    "owner_id": owner["id"],
                    "item_id": f"item-{index}",
                    "envelope": ENVELOPE,
                    "stamp": shared_timestamp,
                },
            )
        await session.commit()

        repository = VaultRepository(session)

        listed = []
        for offset in (0, 2, 4):
            listed.extend(
                await repository.list(
                    owner_id=owner["id"],
                    limit=2,
                    offset=offset,
                )
            )

    listed_ids = [item["id"] for item in listed]

    assert len(listed_ids) == 5
    assert len(set(listed_ids)) == 5
    assert listed_ids == sorted(listed_ids, reverse=True)
