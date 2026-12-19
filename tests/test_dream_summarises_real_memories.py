import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import text

from app import memory_dream
from app.brain import assistant_memory


@pytest.mark.asyncio
async def test_dream_summarises_real_memories(db_session):
    owner = uuid.uuid4()
    session = db_session
    if True:
        await session.execute(text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner})
        await session.execute(text(
            "INSERT INTO public.kemet_memory_items "
            "(id, owner_id, memory_type, content, metadata, created_at, updated_at) "
            "VALUES (:id, :owner_id, 'fact', :content, '{}'::jsonb, now(), now())"
        ), {"id": uuid.uuid4(), "owner_id": owner, "content": "بحب القهوة السادة"})
        await session.execute(text(
            "INSERT INTO public.kemet_memory_items "
            "(id, owner_id, memory_type, content, metadata, created_at, updated_at) "
            "VALUES (:id, :owner_id, 'fact', :content, '{}'::jsonb, now(), now())"
        ), {"id": uuid.uuid4(), "owner_id": owner, "content": "بذاكر رياضيات كل يوم"})
        await session.commit()

        line = await memory_dream.summarise_memories(
            session, str(owner), datetime.now(timezone.utc)
        )
        assert isinstance(line, str)
        assert line.startswith("آخر اللي فاكره منه: ")
        assert "بحب القهوة" in line

        recent = await assistant_memory.recent_session_lines(session, owner_id=owner, limit=3)
        assert isinstance(recent, str)
        assert recent
        assert "بحب القهوة" in recent

        await session.execute(text(
            "DELETE FROM public.kemet_memory_items WHERE owner_id = :owner_id"
        ), {"owner_id": owner})
        await session.execute(text(
            "DELETE FROM public.kemet_session_summaries WHERE user_id = :owner_id"
        ), {"owner_id": str(owner)})
        await session.commit()


@pytest.mark.asyncio
async def test_summarise_memories_returns_none_without_memories(db_session):
    owner = uuid.uuid4()
    session = db_session
    if True:
        await session.execute(text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner})
        line = await memory_dream.summarise_memories(
            session, str(owner), datetime.now(timezone.utc)
        )
        assert line is None

        await session.execute(text(
            "DELETE FROM public.kemet_memory_items WHERE owner_id = :owner_id"
        ), {"owner_id": owner})
        await session.execute(text(
            "DELETE FROM public.kemet_session_summaries WHERE user_id = :owner_id"
        ), {"owner_id": str(owner)})
        await session.commit()