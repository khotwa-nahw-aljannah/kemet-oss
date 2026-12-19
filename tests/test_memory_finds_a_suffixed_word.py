"""A word he said last week is found by the word he uses today.

١٩ ديسمبر ٢٠٢٦: البحث في الذاكرة مطابقة نصية، و«مدرستي» مش بتطابق «المدرسة»
و«امتحاناتي» مش بتطابق «الامتحانات». فكلام قديم محفوظ كان الرد عليه «مفيش
عندي حاجة محفوظة» — ده نقص في المطابقة مش في التخزين.
"""

from uuid import uuid4

import pytest
from sqlalchemy import text

from app.memory_repository import MemoryRepository


@pytest.fixture
async def owner(db_session):
    """مالك حقيقي: الجدول عنده مفتاح خارجي على kemet_users."""
    owner_id = uuid4()
    await db_session.execute(
        text("INSERT INTO public.kemet_users (id) VALUES (:o) ON CONFLICT DO NOTHING"),
        {"o": owner_id},
    )
    await db_session.commit()
    return owner_id


async def test_a_suffixed_word_finds_the_stored_form(db_session, owner):
    repo = MemoryRepository(db_session)
    await repo.create(
        owner_id=owner,
        memory_type="fact",
        content="المدرسة اسمها النيل",
    )

    found = await repo.search(owner_id=owner, query="مدرستي ايه؟")

    assert any("النيل" in item["content"] for item in found)


async def test_a_plural_suffix_also_matches(db_session, owner):
    repo = MemoryRepository(db_session)
    await repo.create(
        owner_id=owner,
        memory_type="fact",
        content="الامتحانات قربت وانا مش جاهز",
    )

    found = await repo.search(owner_id=owner, query="امتحاناتي ايه؟")

    assert any("الامتحانات" in item["content"] for item in found)


async def test_an_unrelated_question_does_not_drag_it_in(db_session, owner):
    repo = MemoryRepository(db_session)
    await repo.create(
        owner_id=owner,
        memory_type="fact",
        content="المدرسة اسمها النيل",
    )

    found = await repo.search(owner_id=owner, query="سعر اللابتوب كام؟")

    assert all("النيل" not in item["content"] for item in found)
