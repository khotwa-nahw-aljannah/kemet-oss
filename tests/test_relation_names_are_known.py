"""أسماء العلاقات بتوصل للتنقية، مش بس اسم صاحب الحساب.

١٧ ديسمبر ٢٠٢٦: الاسم اللي بييجي في النص من غير «اسمه» ماينفعش التنقية
تخمّنه. الحل: الأسماء اللي إحنا متأكدين منها من الداتابيز (العلاقات) بتتبعت
مع الرسائل، ولو واحد منها لسه ظاهر بعد التنقية، الرسائل مش بتتبعت لمزوّد
بيتدرّب على الداتا.
"""

import pytest

from app.brain import entity_memory, prompt_privacy

SETUP = [
    "CREATE TABLE IF NOT EXISTS public.kemet_user_entities (id BIGSERIAL PRIMARY KEY, user_id UUID NOT NULL, entity_key TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'شخص', created_at TIMESTAMPTZ NOT NULL DEFAULT now(), UNIQUE (user_id, entity_key))",
    "CREATE TABLE IF NOT EXISTS public.kemet_user_relations (id BIGSERIAL PRIMARY KEY, user_id UUID NOT NULL, subject_key TEXT NOT NULL, relation TEXT NOT NULL, object_key TEXT NOT NULL, domain TEXT NOT NULL DEFAULT '', confidence DOUBLE PRECISION NOT NULL DEFAULT 0.5, confirmations INTEGER NOT NULL DEFAULT 0, contradictions INTEGER NOT NULL DEFAULT 0, updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), UNIQUE (user_id, subject_key, relation, object_key))",
]


async def _setup(db_session_factory, owner):
    async with db_session_factory() as session:
        for statement in SETUP:
            await session.execute(__import__("sqlalchemy").text(statement))
        await session.execute(__import__("sqlalchemy").text(
            "DELETE FROM public.kemet_user_relations WHERE user_id = :o"), {"o": str(owner)})
        await session.execute(__import__("sqlalchemy").text(
            "DELETE FROM public.kemet_user_entities WHERE user_id = :o"), {"o": str(owner)})
        await session.commit()


@pytest.mark.asyncio
async def test_a_relation_name_is_collected_and_blocks_the_send(db_session_factory):
    import uuid

    owner = uuid.uuid4()
    await _setup(db_session_factory, owner)
    async with db_session_factory() as session:
        await entity_memory.relate(session, str(owner), "محمد", "أخو", "أحمد")
        rows = await entity_memory.relations(session, str(owner))
        await session.commit()

    names = {row["subject"] for row in rows} | {row["object"] for row in rows}
    assert "محمد" in names

    # الاسم في النص من غير «اسمه» — التنقية لوحدها مش هتمسكه، لكن قائمة
    # الأسماء المعروفة بتمنع الإرسال.
    messages = [{"role": "user", "text": "محمد بياخد درس رياضة السبت"}]
    assert prompt_privacy.for_provider(messages, "train", known_names=names) is None
    assert prompt_privacy.for_provider(messages, "no_train", known_names=names) is not None
