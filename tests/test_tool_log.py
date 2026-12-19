"""سجل تنفيذ الأدوات: بيسجّل النوع بس، والفشل في التسجيل مايوقفش الأداة.

القواعد تحت الاختبار: سطر لكل استدعاء، الأحدث الأول، كل مالك بيشوف سجله
بس، الخطأ بيتحفظ كاسم استثناء مش كنص كامل، ولو الجدول وقع الأداة بتكمل.
"""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text

from app import tool_log


async def _owner(session):
    owner_id = uuid.uuid4()
    await session.execute(text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner_id})
    await session.commit()
    return owner_id


@pytest.mark.asyncio
async def test_a_run_is_recorded_and_read_back(db_session):
    owner_id = await _owner(db_session)
    await tool_log.record(db_session, owner_id=owner_id, tool="time.now",
                          ok=True, duration_ms=12)
    rows = await tool_log.recent(db_session, owner_id=owner_id)
    assert len(rows) == 1
    assert rows[0]["tool"] == "time.now"
    assert rows[0]["ok"] is True
    assert rows[0]["duration_ms"] == 12
    assert rows[0]["error_kind"] == ""
    assert rows[0]["at"]


@pytest.mark.asyncio
async def test_newest_first_and_limit_respected(db_session):
    owner_id = await _owner(db_session)
    for name in ("time.now", "math.calc", "web.search"):
        await tool_log.record(db_session, owner_id=owner_id, tool=name,
                              ok=True, duration_ms=5)
    rows = await tool_log.recent(db_session, owner_id=owner_id, limit=2)
    assert [row["tool"] for row in rows] == ["web.search", "math.calc"]


@pytest.mark.asyncio
async def test_one_owner_never_sees_another_owners_runs(db_session):
    mine, theirs = await _owner(db_session), await _owner(db_session)
    await tool_log.record(db_session, owner_id=theirs, tool="math.calc",
                          ok=True, duration_ms=3)
    rows = await tool_log.recent(db_session, owner_id=mine)
    assert rows == []


@pytest.mark.asyncio
async def test_a_failure_keeps_the_exception_kind_not_a_long_message(db_session):
    owner_id = await _owner(db_session)
    await tool_log.record(db_session, owner_id=owner_id, tool="web.search", ok=False,
                          duration_ms=900, error_kind="ToolError" + "x" * 200)
    rows = await tool_log.recent(db_session, owner_id=owner_id)
    assert rows[0]["ok"] is False
    assert len(rows[0]["error_kind"]) <= 80


@pytest.mark.asyncio
async def test_recording_never_breaks_the_tool(db_session):
    """لو الكتابة وقعت، الأداة بتكمل — السجل مش أهم من الشغل نفسه."""
    class Broken:
        async def execute(self, *args, **kwargs):
            raise RuntimeError("database is down")

        async def commit(self):
            raise RuntimeError("database is down")

    await tool_log.record(Broken(), owner_id=uuid.uuid4(), tool="time.now",
                          ok=True, duration_ms=1)   # مفيش استثناء


@pytest.mark.asyncio
async def test_negative_duration_is_clamped(db_session):
    owner_id = await _owner(db_session)
    await tool_log.record(db_session, owner_id=owner_id, tool="time.now",
                          ok=True, duration_ms=-50)
    rows = await tool_log.recent(db_session, owner_id=owner_id)
    assert rows[0]["duration_ms"] == 0
