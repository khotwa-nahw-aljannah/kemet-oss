"""Memory that the brain can actually read back.

The table and its adapter existed before this release but nothing ever read
from it. These cover the read path the drafting context depends on.
"""

import uuid

import pytest
import pytest_asyncio
from sqlalchemy import text

from app.memory_repository import MemoryRepository



@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


async def seed_owner(session, owner_id):
    await session.execute(
        text(
            """
            INSERT INTO kemet_users (id)
            VALUES (:owner_id)
            ON CONFLICT (id) DO NOTHING
            """
        ),
        {"owner_id": owner_id},
    )
    await session.commit()


async def test_search_finds_arabic_text_and_skips_other_owners(db_session):
    owner_id = uuid.uuid4()
    other_owner = uuid.uuid4()
    await seed_owner(db_session, owner_id)
    await seed_owner(db_session, other_owner)

    repository = MemoryRepository(db_session)
    await repository.create(
        owner_id=owner_id,
        memory_type="fact",
        content="أحمد بيذاكر فيزياء كل يوم بعد المغرب",
    )
    await repository.create(
        owner_id=owner_id,
        memory_type="fact",
        content="بيسجل فيديوهات للقناة الدينية",
    )
    await repository.create(
        owner_id=other_owner,
        memory_type="fact",
        content="حد تاني بيذاكر فيزياء",
    )

    hits = await repository.search(
        owner_id=owner_id,
        query="فيزياء",
        limit=10,
    )

    assert len(hits) == 1
    assert "فيزياء" in hits[0]["content"]
    assert hits[0]["owner_id"] == owner_id


async def test_empty_query_returns_the_newest_rows(db_session):
    owner_id = uuid.uuid4()
    await seed_owner(db_session, owner_id)

    repository = MemoryRepository(db_session)
    for index in range(3):
        await repository.create(
            owner_id=owner_id,
            memory_type="fact",
            content=f"حقيقة رقم {index}",
        )

    rows = await repository.search(owner_id=owner_id, query="", limit=2)

    assert len(rows) == 2
    assert rows[0]["content"] == "حقيقة رقم 2"


async def test_memory_type_filter_and_archived_rows(db_session):
    owner_id = uuid.uuid4()
    await seed_owner(db_session, owner_id)

    repository = MemoryRepository(db_session)
    turn = await repository.create(
        owner_id=owner_id,
        memory_type="conversation",
        content="رسالة قديمة عن المذاكرة",
    )
    await repository.create(
        owner_id=owner_id,
        memory_type="fact",
        content="حقيقة عن المذاكرة",
    )
    await repository.archive(
        owner_id=owner_id,
        memory_id=uuid.UUID(str(turn["id"])),
    )

    facts = await repository.search(
        owner_id=owner_id,
        query="المذاكرة",
        memory_types=["fact"],
    )
    everything = await repository.search(
        owner_id=owner_id,
        query="المذاكرة",
    )

    assert [row["memory_type"] for row in facts] == ["fact"]
    assert all(row["archived_at"] is None for row in everything)
    assert len(everything) == 1
