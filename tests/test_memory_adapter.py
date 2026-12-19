"""The memory adapter's read and write round trip."""

import uuid
from uuid import UUID

import pytest

from app.adapters.memory import MemoryAdapter
from app.auth_service import AuthService

PASSWORD = "correct-horse-battery"


@pytest.mark.asyncio
async def test_memory_adapter_round_trip(db_session_factory):
    """
    Every method serialized a SQLAlchemy RowMapping as if it were a Row.
    A RowMapping has no _mapping attribute, so create, get and list all
    raised AttributeError before returning anything.
    """
    async with db_session_factory() as session:
        owner = await AuthService(session).register(
            email=f"adapter-{uuid.uuid4().hex[:12]}@example.com",
            password=PASSWORD,
            display_name="Adapter Owner",
        )

        adapter = MemoryAdapter(session)

        created = await adapter.create(
            owner_id=owner["id"],
            content="remember the milk",
            memory_type="fact",
        )

        assert created["content"] == "remember the milk"

        fetched = await adapter.get(
            owner_id=owner["id"],
            memory_id=UUID(created["id"]),
        )

        assert fetched["id"] == created["id"]

        listed = await adapter.list(owner_id=owner["id"])

    assert [item["id"] for item in listed] == [created["id"]]
