"""عدّادات بوابة الصلاحيات: الأرقام اللي /health/tool-permissions بيرجّعها (١٩ ديسمبر ٢٠٢٦)."""

import uuid

import pytest

from app.tool_permissions import ToolPermissions
from app.tool_permissions_health import snapshot


def _owner() -> str:
    return str(uuid.uuid4())


@pytest.mark.asyncio
async def test_snapshot_returns_numbers_and_no_error(db_session):
    data = await snapshot(db_session)
    assert "error" not in data, data.get("error")
    assert isinstance(data["asks"]["asks"], int)
    assert isinstance(data["grants"]["grants"], int)
    assert isinstance(data["history"], int)


@pytest.mark.asyncio
async def test_a_pending_gate_shows_up_as_pending(db_session):
    before = await snapshot(db_session)
    perms = ToolPermissions(db_session)
    await perms.ensure_tables()
    result = await perms.gate(owner_id=_owner(), tool_name=f"t.{uuid.uuid4().hex}", args={})
    assert result["verdict"] == "ask"
    after = await snapshot(db_session)
    assert after["asks"]["pending"] == before["asks"]["pending"] + 1
    assert after["asks"]["asks"] == before["asks"]["asks"] + 1
    assert after["recent"][0]["decision"] == "pending"


@pytest.mark.asyncio
async def test_always_creates_one_active_grant_and_history_rows(db_session):
    before = await snapshot(db_session)
    perms = ToolPermissions(db_session)
    await perms.ensure_tables()
    pending = await perms.gate(owner_id=_owner(), tool_name=f"t.{uuid.uuid4().hex}", args={})
    decided = await perms.decide(ask_id=pending["ask_id"], choice="always")
    assert decided["verdict"] == "run"
    after = await snapshot(db_session)
    assert after["asks"]["always"] == before["asks"]["always"] + 1
    assert after["asks"]["pending"] == before["asks"]["pending"]
    assert after["grants"]["active"] == before["grants"]["active"] + 1
    assert after["history"] >= before["history"] + 2
