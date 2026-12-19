"""ذاكرة الكيانات والعلاقات: العلاقة بتتسجل مرة، والتأكيد بيقوّيها، والتكذيب بيضعّفها."""

import asyncio
import os

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.brain import entity_memory


def _run(coro):
    return asyncio.run(coro)


async def _with_session(callback):
    # الرابط جاي من البيئة بصيغة `postgresql://` عادةً؛ محرك asyncpg محتاج
    # السواقة صريحة، وإلا SQLAlchemy تختار psycopg2 المتزامن وتفشل.
    url = os.environ["KEMET_TEST_DATABASE_URL"]
    if url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://"):]
    engine = create_async_engine(url)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        await entity_memory.ensure_tables(session)
        await session.execute(text("DELETE FROM public.kemet_user_relations WHERE user_id LIKE 'em-%'"))
        await session.execute(text("DELETE FROM public.kemet_user_entities WHERE user_id LIKE 'em-%'"))
        await session.execute(text("DELETE FROM public.kemet_domain_trust WHERE user_id LIKE 'em-%'"))
        await session.commit()
        try:
            return await callback(session)
        finally:
            await session.execute(text("DELETE FROM public.kemet_user_relations WHERE user_id LIKE 'em-%'"))
            await session.execute(text("DELETE FROM public.kemet_user_entities WHERE user_id LIKE 'em-%'"))
            await session.execute(text("DELETE FROM public.kemet_domain_trust WHERE user_id LIKE 'em-%'"))
            await session.commit()
            await engine.dispose()


def test_the_same_name_in_two_spellings_is_one_entity():
    async def check(session):
        await entity_memory.remember_entity(session, "em-1", "محمّد")
        await entity_memory.remember_entity(session, "em-1", "محمد")
        return (await session.execute(text(
            "SELECT count(*) FROM public.kemet_user_entities WHERE user_id = 'em-1'"))).scalar()

    assert _run(_with_session(check)) == 1


def test_repeating_a_relation_confirms_it_instead_of_duplicating_it():
    async def check(session):
        await entity_memory.relate(session, "em-2", "محمد", "أخو", "أحمد", domain="ناس")
        second = await entity_memory.relate(session, "em-2", "محمد", "أخو", "أحمد", domain="ناس")
        rows = await entity_memory.relations(session, "em-2")
        return second, rows

    second, rows = _run(_with_session(check))
    assert len(rows) == 1
    assert second["confirmations"] == 2
    assert second["confidence"] > 0.8


def test_a_contradiction_lowers_confidence_and_the_domain_trust():
    async def check(session):
        await entity_memory.relate(session, "em-3", "سارة", "أخت", "أحمد", domain="ناس")
        before = await entity_memory.trust(session, "em-3", "ناس")
        removed = await entity_memory.contradict(session, "em-3", "سارة", "أخت", "أحمد",
                                                 domain="ناس")
        after = await entity_memory.trust(session, "em-3", "ناس")
        rows = await entity_memory.relations(session, "em-3")
        return removed, before, after, rows

    removed, before, after, rows = _run(_with_session(check))
    assert removed == 1
    assert rows[0]["confidence"] < 0.8
    assert after["score"] < before["score"]


def test_domain_trust_levels_start_in_the_middle_and_move_with_evidence():
    async def check(session):
        fresh = await entity_memory.trust(session, "em-4", "فلوس")
        for _ in range(6):
            await entity_memory.note_trust(session, "em-4", "فلوس", ok=True)
        high = await entity_memory.trust(session, "em-4", "فلوس")
        # مجال تاني: تكذيبات بس. (٦ صح و٦ غلط = ٠.٥ = متوسط، وده صح منطقيًا.)
        for _ in range(6):
            await entity_memory.note_trust(session, "em-4", "صحة", ok=False)
        low = await entity_memory.trust(session, "em-4", "صحة")
        return fresh, high, low

    fresh, high, low = _run(_with_session(check))
    assert fresh["level"] == "متوسط" and fresh["score"] == 0.5
    assert high["level"] == "واثق"
    assert low["level"] == "ضعيف"


def test_forgetting_an_entity_takes_its_relations_with_it():
    async def check(session):
        await entity_memory.relate(session, "em-5", "خالد", "زميل", "أحمد", domain="ناس")
        await entity_memory.relate(session, "em-5", "أحمد", "يدرس", "الفقه", domain="دراسة")
        removed = await entity_memory.forget_entity(session, "em-5", "خالد")
        return removed, await entity_memory.relations(session, "em-5")

    removed, rows = _run(_with_session(check))
    assert removed == 1
    assert len(rows) == 1 and rows[0]["subject"] == "أحمد"


def test_the_context_block_picks_the_relations_that_match_the_message():
    async def check(session):
        await entity_memory.relate(session, "em-6", "محمد", "أخو", "أحمد", domain="ناس")
        await entity_memory.relate(session, "em-6", "أحمد", "يدرس", "الفقه الشافعي",
                                   domain="دراسة")
        relevant = await entity_memory.context_block(session, "em-6", "الفقه بكرة")
        unrelated = await entity_memory.context_block(session, "em-6", "الطقس النهاردة")
        return relevant, unrelated

    relevant, unrelated = _run(_with_session(check))
    assert "الفقه الشافعي" in relevant
    assert relevant.index("الفقه") < relevant.index("محمد")
    # الرسالة اللي مالهاش علاقة: بيفضل يقول اللي عنده بدل ما يسكت أو يخترع.
    assert "محمد" in unrelated


def test_an_empty_memory_gives_no_block():
    async def check(session):
        return await entity_memory.context_block(session, "em-7", "أي حاجة")

    assert _run(_with_session(check)) == ""


def test_relation_command_parses_three_parts():
    from app.brain import memory_commands

    parsed = memory_commands.parse("اربط: أحمد → أخو → محمد")
    assert parsed == {"action": "relate", "subject": "أحمد", "relation": "أخو",
                      "object": "محمد"}
    assert memory_commands.parse("اربط: أحمد") is None


def test_the_domain_is_guessed_from_the_relation_word():
    async def check(session):
        await entity_memory.relate(session, "em-8", "محمد", "أخو", "أحمد")
        await entity_memory.relate(session, "em-8", "أحمد", "يدرس", "الفقه")
        return await entity_memory.relations(session, "em-8")

    rows = _run(_with_session(check))
    by_relation = {row["relation"]: row["domain"] for row in rows}
    assert by_relation["أخو"] == "ناس"
    assert by_relation["يدرس"] == "دراسة"


def test_a_doubted_relation_is_kept_but_not_put_in_the_prompt():
    async def check(session):
        await entity_memory.relate(session, "em-9", "سارة", "أخت", "أحمد", domain="ناس")
        await entity_memory.contradict(session, "em-9", "سارة", "أخت", "أحمد", domain="ناس")
        stored = await entity_memory.relations(session, "em-9")
        block = await entity_memory.context_block(session, "em-9", "سارة")
        return stored, block

    stored, block = _run(_with_session(check))
    assert len(stored) == 1 and stored[0]["confidence"] < 0.5
    assert "سارة" not in block


def test_the_relations_block_reaches_the_model_prompt(db_session_factory, monkeypatch):
    """مش بس الدالة بتطلع بلوك — لازم البلوك يوصل للموديل فعلًا في الستريم."""
    import uuid
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app import model_registry, tool_intent
    from app.api import router as api_router
    from app.db import get_session
    from app.security import get_current_user

    owner = uuid.uuid4()

    class Recording:
        def __init__(self):
            self.seen = []

        async def stream(self, messages):
            self.seen.append(messages)
            yield "تمام."

    provider = Recording()

    async def _no_tool(text):
        return None

    monkeypatch.setattr(tool_intent, "handle", _no_tool)
    monkeypatch.setattr(tool_intent, "detect", lambda text: None)
    monkeypatch.setattr(model_registry, "usable", lambda: [SimpleNamespace(key="fake")])
    monkeypatch.setattr(model_registry, "build", lambda entry: provider)
    monkeypatch.setattr(model_registry, "record", lambda *a, **k: None)

    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        # إغلاق صريح: الرد ستريم بيسيب الاعتماد مفتوح، والاتصال المفتوح
        # بيمنع TRUNCATE الجداول قبل الاختبار اللي بعده، فاختبارات الملف
        # اللي بعده بتشوف صفوف قديمة وتسقط كلها.
        session = db_session_factory()
        try:
            yield session
        finally:
            await session.close()

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))

    client = TestClient(app, raise_server_exceptions=False)

    async def seed():
        async with db_session_factory() as session:
            await entity_memory.ensure_tables(session)
            await entity_memory.relate(session, str(owner), "محمد", "أخو", "أحمد")

    _run(seed())

    # مدير السياق بيقفل بوابة الاختبار وبيصفّي الاعتمادات المعلّقة: من غيره
    # الرد الستريم بيسيب جلسة مفتوحة، والاتصال المفتوح بيمنع TRUNCATE الجداول
    # قبل الاختبار اللي بعده.
    with client:
        with client.stream("POST", "/api/chat/stream",
                           json={"message": "محمد أخويا صح؟"}) as response:
            body = "".join(response.iter_text())
            response.close()

    assert "تمام" in body
    sent = "\n".join(str(message) for message in provider.seen[0])
    assert "علاقات معروفة عندك" in sent
    assert "محمد" in sent and "أخو" in sent


def test_a_fact_about_an_entity_is_found_when_you_ask_about_that_entity():
    from app.brain import assistant_memory

    async def check(session):
        await entity_memory.ensure_tables(session)
        await assistant_memory.ensure_tables(session)
        await entity_memory.remember_entity(session, "em-10", "محمد")
        await assistant_memory.remember(session, "em-10", "محمد بيدرس الفقه الشافعي")
        await assistant_memory.remember(session, "em-10", "بيحب الشاي الأخضر")
        return (await entity_memory.facts_about(session, "em-10", "محمد"),
                await entity_memory.facts_about(session, "em-10", "سارة"))

    about_mohamed, about_sara = _run(_with_session(check))
    assert any("الفقه الشافعي" in fact for fact in about_mohamed)
    assert all("الشاي" not in fact for fact in about_mohamed)
    assert about_sara == []


def test_the_block_carries_facts_about_the_entity_being_asked_about():
    from app.brain import assistant_memory

    async def check(session):
        await entity_memory.ensure_tables(session)
        await assistant_memory.ensure_tables(session)
        await entity_memory.relate(session, "em-11", "محمد", "أخو", "أحمد")
        await assistant_memory.remember(session, "em-11", "محمد بيدرس الفقه الشافعي")
        return await entity_memory.context_block(session, "em-11", "محمد عامل إيه؟")

    block = _run(_with_session(check))
    assert "محمد ← أخو ← أحمد" in block
    assert "حقائق عن محمد" in block
    assert "الفقه الشافعي" in block
