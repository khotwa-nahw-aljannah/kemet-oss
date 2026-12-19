"""البند ١: ذاكرة بين الجلسات — حقائق بمصدرها، كيانات، وبتفضل بعد إعادة التشغيل.

كل اختبار هنا بيقيس حاجة واحدة بند واحد قالها أحمد:
- «حقائق مسطحة بمصدرها»: البند بيروح للموديل ومعاه مصدره (جملة أحمد نفسه).
- «بتفضل موجودة بعد إعادة التشغيل»: بنكتب في عملية، وبنقرا في عملية تانية.
- «ذاكرة كيانات/علاقات»: سؤال عن شخص معروف بيوصل للموديل بالعلاقات.
- الجداول موجودة من الميجريشن، مش من أثر جانبي وقت الإقلاع.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import text

PROJECT_ROOT = Path(__file__).resolve().parents[1]

import pytest_asyncio


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    """جلسة في نفس حلقة الاختبار: الجلسة المشتركة بتضرب «different loop»."""
    async with db_session_factory() as session:
        yield session


MEMORY_TABLES = (
    "kemet_user_facts",
    "kemet_session_summaries",
    "kemet_identities",
    "kemet_user_entities",
    "kemet_user_relations",
    "kemet_domain_trust",
    "kemet_fact_entities",
)


async def test_the_memory_tables_come_from_the_migration_alone(db_session):
    """الميجريشن لوحده بيعمل الجداول — من غير أي ensure_tables وقت الإقلاع.

    الجداول دي كانت بتتعمل جوه try تحميل المنهج في app/main.py. لو التحميل
    وقع، الجداول مااتتعملتش، وكل كتابة ذاكرة بتفشل في صمت (كل النداءات
    ملفوفة في try). الاختبار بيعمل schema فاضي، بيجري الميجريشن عليه بس،
    وبيسأل: الجداول موجودة؟
    """
    import re

    schema = "memory_migration_probe"
    await db_session.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
    await db_session.execute(text(f'CREATE SCHEMA "{schema}"'))
    sql = (
        PROJECT_ROOT / "migrations" / "0353_memory_identity.sql"
    ).read_text(encoding="utf-8")
    isolated = re.sub(
        r"(?<![A-Za-z0-9_])public\.", f'"{schema}".', sql, flags=re.IGNORECASE
    )
    connection = await db_session.connection()
    raw = await connection.get_raw_connection()
    await raw.driver_connection.execute(isolated)

    created = set(
        (
            await db_session.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = :schema"),
                {"schema": schema},
            )
        ).scalars().all()
    )
    await db_session.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
    await db_session.commit()

    for table in MEMORY_TABLES + ("kemet_person_links", "kemet_vault_boxes",
                                  "kemet_device_queue"):
        assert table in created, table


def test_a_fact_written_by_one_process_is_read_by_the_next(db_session_factory):
    """إعادة تشغيل حقيقية: عمليتين منفصلتين، نفس القاعدة.

    الذاكرة اللي في الرام بتضيع مع العملية. الاختبار ده بيثبت إن الحقائق
    والعلاقات في القاعدة، مش في ذاكرة العملية: عملية بتكتب، وعملية تانية
    (عملية جديدة تمامًا، من غير أي حالة مشتركة) بتقرا.
    """
    url = os.environ["KEMET_TEST_DATABASE_URL"]
    user = "restart-probe-1"

    write = f"""
import asyncio
from app.brain import assistant_memory, entity_memory

async def main():
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    engine = create_async_engine({url!r})
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        await assistant_memory.remember(
            session, {user!r}, "أحمد بيذاكر الفقه الصبح",
            kind="personal", confidence=0.9,
            source_message="أنا بذاكر الفقه الصبح قبل المدرسة",
        )
        await entity_memory.relate(session, {user!r}, "محمد", "أخو", "أحمد")
    await engine.dispose()

asyncio.run(main())
"""

    read = f"""
import asyncio, json
from app.brain import assistant_memory, entity_memory

async def main():
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    engine = create_async_engine({url!r})
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        facts = await assistant_memory.facts(session, {user!r})
        relations = await entity_memory.relations(session, {user!r})
        block = await assistant_memory.prompt_block(session, {user!r}, query="بذاكر إمتى؟")
    await engine.dispose()
    print(json.dumps({{"facts": facts, "relations": relations, "block": block}},
                     ensure_ascii=False))

asyncio.run(main())
"""

    env = dict(os.environ, PYTHONPATH=str(PROJECT_ROOT))
    first = subprocess.run(
        [sys.executable, "-c", write], cwd=PROJECT_ROOT, env=env,
        capture_output=True, text=True, timeout=120,
    )
    assert first.returncode == 0, first.stderr[-2000:]

    second = subprocess.run(
        [sys.executable, "-c", read], cwd=PROJECT_ROOT, env=env,
        capture_output=True, text=True, timeout=120,
    )
    assert second.returncode == 0, second.stderr[-2000:]

    payload = json.loads(second.stdout.strip().splitlines()[-1])
    assert any("الفقه" in fact["fact"] for fact in payload["facts"])
    assert payload["relations"] and payload["relations"][0]["relation"] == "أخو"
    # والحقائق بتروح للموديل ومعاها مصدرها من كلامه.
    assert "الفقه" in payload["block"]
    assert "من كلامك" in payload["block"]


async def test_the_prompt_block_carries_the_source_of_each_fact(db_session):
    from app.brain import assistant_memory

    await assistant_memory.ensure_tables(db_session)
    await assistant_memory.remember(
        db_session, "source-probe", "أحمد بيدرس الفقه الشافعي",
        source_message="أنا بدرس الفقه الشافعي في الأزهر",
    )
    block = await assistant_memory.prompt_block(db_session, "source-probe", query="بدرس إيه؟")
    assert "الفقه الشافعي" in block
    # المصدر لازم يبان: الحقيقة من غير مصدر بتقرا كأنها من المنهج.
    assert "من كلامك" in block
    assert "بدرس الفقه الشافعي" in block


async def test_a_fact_keeps_its_source_in_the_row(db_session):
    from app.brain import assistant_memory

    await assistant_memory.ensure_tables(db_session)
    await assistant_memory.remember(
        db_session, "source-probe-2", "أحمد بيحب القهوة السادة",
        source_message="بحب القهوة السادة",
    )
    facts = await assistant_memory.facts(db_session, "source-probe-2")
    assert facts and facts[0]["source"] == "بحب القهوة السادة"


async def test_a_question_about_a_known_person_pulls_memory(db_session):
    """«محمد أخويا صح؟» مافيهاش كلمة شخصية، وكانت بتعدي من غير ذاكرة."""
    from app.brain import entity_memory

    await entity_memory.ensure_tables(db_session)
    await entity_memory.relate(db_session, "entity-probe", "محمد", "أخو", "أحمد")
    assert await entity_memory.known_entity_named(
        db_session, "entity-probe", "محمد أخويا صح؟"
    ) == "محمد"
    # ومش أي كلمة: الاسم لازم يكون محفوظ عندنا فعلًا.
    assert await entity_memory.known_entity_named(
        db_session, "entity-probe", "الحديث النبوي إمتى؟"
    ) is None
    block = await entity_memory.context_block(db_session, "entity-probe", "محمد أخويا صح؟")
    assert "محمد ← أخو ← أحمد" in block
