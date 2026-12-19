"""
Stable paging for the memory and connector-account lists.

Both lists sort newest first and page with LIMIT/OFFSET. Rows written in the
same instant share a timestamp, and a timestamp-only sort leaves their order
undefined, so a client walking pages can see a row twice and miss another.
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app.auth_service import AuthService
from app.connector_accounts import ConnectorAccountsRepository
from app.memory_repository import MemoryRepository

PASSWORD = "correct-horse-battery"


async def _register_owner(session, prefix: str) -> dict:
    return await AuthService(session).register(
        email=f"{prefix}-{uuid.uuid4().hex[:12]}@example.com",
        password=PASSWORD,
        display_name=f"{prefix} owner",
    )


def _shared_timestamp() -> datetime:
    return datetime.now(timezone.utc) - timedelta(minutes=5)


@pytest.mark.asyncio
async def test_memory_list_breaks_updated_at_ties_by_id(db_session_factory):
    async with db_session_factory() as session:
        owner = await _register_owner(session, "memory")
        stamp = _shared_timestamp()

        for index in range(5):
            await session.execute(
                text(
                    """
                    INSERT INTO public.kemet_memory_items (
                        owner_id,
                        memory_type,
                        content,
                        created_at,
                        updated_at
                    )
                    VALUES (:owner_id, 'note', :content, :stamp, :stamp)
                    """
                ),
                {
                    "owner_id": owner["id"],
                    "content": f"memory {index}",
                    "stamp": stamp,
                },
            )
        await session.commit()

        repository = MemoryRepository(session)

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


@pytest.mark.asyncio
async def test_connector_account_list_breaks_created_at_ties_by_id(
    db_session_factory,
):
    async with db_session_factory() as session:
        owner = await _register_owner(session, "accounts")
        stamp = _shared_timestamp()

        for index in range(5):
            await session.execute(
                text(
                    """
                    INSERT INTO public.kemet_connector_accounts (
                        owner_id,
                        provider,
                        external_account_id,
                        display_name,
                        credential_ref,
                        status,
                        created_at,
                        updated_at
                    )
                    VALUES (
                        :owner_id,
                        'telegram',
                        :external_account_id,
                        :display_name,
                        'secret://test',
                        'active',
                        :stamp,
                        :stamp
                    )
                    """
                ),
                {
                    "owner_id": owner["id"],
                    "external_account_id": f"account-{index}",
                    "display_name": f"account {index}",
                    "stamp": stamp,
                },
            )
        await session.commit()

        repository = ConnectorAccountsRepository(session)

        listed = []
        for offset in (0, 2, 4):
            listed.extend(
                await repository.list_owned(
                    owner_id=owner["id"],
                    limit=2,
                    offset=offset,
                )
            )

    listed_ids = [account["id"] for account in listed]

    assert len(listed_ids) == 5
    assert len(set(listed_ids)) == 5
    assert listed_ids == sorted(listed_ids, reverse=True)
