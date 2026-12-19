"""The vault adapter's envelope round trip."""

import uuid

import pytest

from app.adapters.vault import VaultAdapter
from app.auth_service import AuthService

PASSWORD = "correct-horse-battery"

ENVELOPE = {
    "version": 2,
    "wrapped_dek": "wrapped",
    "wrap_nonce": "wrap-nonce",
    "ciphertext": "cipher",
    "nonce": "nonce",
    "kdf": {"name": "hkdf-sha256"},
}


@pytest.mark.asyncio
async def test_vault_adapter_round_trip(db_session_factory):
    async with db_session_factory() as session:
        owner = await AuthService(session).register(
            email=f"vault-adapter-{uuid.uuid4().hex[:12]}@example.com",
            password=PASSWORD,
            display_name="Vault Adapter Owner",
        )

        adapter = VaultAdapter(session)
        item_id = uuid.uuid4()

        created = await adapter.put_envelope(
            owner_id=owner["id"],
            item_id=item_id,
            encrypted_envelope=ENVELOPE,
        )

        assert created["item_id"] == str(item_id)

        fetched = await adapter.get_envelope(
            owner_id=owner["id"],
            item_id=item_id,
        )

        assert fetched["item_id"] == str(item_id)

        listed = await adapter.list_envelopes(owner_id=owner["id"])

        assert [item["item_id"] for item in listed] == [str(item_id)]

        deleted = await adapter.delete_envelope(
            owner_id=owner["id"],
            item_id=item_id,
        )

    assert deleted is True


@pytest.mark.asyncio
async def test_two_owners_can_store_the_same_item_id(db_session_factory):
    """
    The row's primary key used to be the client's item id, so two owners
    that picked the same item id collided on the primary key and the second
    save failed. Uniqueness belongs to (owner, item id), not to the item id
    alone.
    """
    async with db_session_factory() as session:
        owner_a = await AuthService(session).register(
            email=f"vault-a-{uuid.uuid4().hex[:12]}@example.com",
            password=PASSWORD,
            display_name="Vault Owner A",
        )
        owner_b = await AuthService(session).register(
            email=f"vault-b-{uuid.uuid4().hex[:12]}@example.com",
            password=PASSWORD,
            display_name="Vault Owner B",
        )

        adapter = VaultAdapter(session)
        shared_item_id = uuid.uuid4()

        await adapter.put_envelope(
            owner_id=owner_a["id"],
            item_id=shared_item_id,
            encrypted_envelope=ENVELOPE,
        )
        await adapter.put_envelope(
            owner_id=owner_b["id"],
            item_id=shared_item_id,
            encrypted_envelope=ENVELOPE,
        )

        stored_a = await adapter.get_envelope(
            owner_id=owner_a["id"],
            item_id=shared_item_id,
        )
        stored_b = await adapter.get_envelope(
            owner_id=owner_b["id"],
            item_id=shared_item_id,
        )

    assert stored_a["item_id"] == str(shared_item_id)
    assert stored_b["item_id"] == str(shared_item_id)
