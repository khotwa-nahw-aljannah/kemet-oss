"""بوابة صلاحيات الأدوات: الافتراضي سؤال، مش مسموح.

القاعدة من صاحب الحساب: «الافتراضي سؤال». و«دائم» على اسم الفعل + هاش
الوسائط، والمدمّر بيسأل كل مرة وماينفعش له إذن دائم. (١٩ ديسمبر ٢٠٢٦)
"""

import uuid

import pytest

from app import tool_permissions as tp


def _owner() -> str:
    return str(uuid.uuid4())


@pytest.mark.asyncio
async def test_a_call_with_no_grant_asks_first(db_session):
    # مفيش صف إذن = سؤال، مش مسموح
    gate = tp.ToolPermissions(db_session)
    await gate.ensure_tables()
    owner = _owner()
    verdict = await gate.gate(owner_id=owner, tool_name="memory.remember",
                              args={"fact": "بحب القهوة"}, destructive=False)
    assert verdict["verdict"] == tp.ASK
    assert verdict["ask_id"] is not None


@pytest.mark.asyncio
async def test_allow_once_is_consumed_and_the_next_call_asks_again(db_session):
    # «مرة واحدة» بتستهلك نفسها
    gate = tp.ToolPermissions(db_session)
    await gate.ensure_tables()
    owner = _owner()
    args = {"fact": "بحب القهوة"}
    first = await gate.gate(owner_id=owner, tool_name="memory.remember", args=args)
    decision = await gate.decide(ask_id=first["ask_id"], choice="allow_once")
    assert decision["verdict"] == tp.RUN
    # القسيمة بتتستهلك عند أول استخدام: الأول RUN، اللي بعده ASK.
    assert (await gate.gate(owner_id=owner, tool_name="memory.remember",
                            args=args))["verdict"] == tp.RUN
    second = await gate.gate(owner_id=owner, tool_name="memory.remember", args=args)
    assert second["verdict"] == tp.ASK


@pytest.mark.asyncio
async def test_always_is_for_these_exact_arguments_only(db_session):
    # «دائم» على فعل + هاش وسائط: نفس الوسائط بتمشي، وغيرها بيسأل
    gate = tp.ToolPermissions(db_session)
    await gate.ensure_tables()
    owner = _owner()
    args = {"fact": "بحب القهوة"}
    first = await gate.gate(owner_id=owner, tool_name="memory.remember", args=args)
    granted = await gate.decide(ask_id=first["ask_id"], choice="always")
    assert granted["verdict"] == tp.RUN, granted
    same = await gate.gate(owner_id=owner, tool_name="memory.remember", args=args)
    assert same["verdict"] == tp.RUN
    other = await gate.gate(owner_id=owner, tool_name="memory.remember",
                            args={"fact": "بحب الشاي"})
    assert other["verdict"] == tp.ASK


@pytest.mark.asyncio
async def test_a_destructive_action_asks_every_time_and_cannot_be_granted(db_session):
    # المدمّر بيسأل كل مرة، و«دائم» بيترفض له صراحة
    gate = tp.ToolPermissions(db_session)
    await gate.ensure_tables()
    owner = _owner()
    args = {"path": "/tmp/x"}
    first = await gate.gate(owner_id=owner, tool_name="files.delete", args=args, destructive=True)
    assert first["verdict"] == tp.ASK
    with pytest.raises(ValueError):
        await gate.decide(ask_id=first["ask_id"], choice="always")
    await gate.decide(ask_id=first["ask_id"], choice="allow_once")
    again = await gate.gate(owner_id=owner, tool_name="files.delete", args=args, destructive=True)
    assert again["verdict"] == tp.ASK


@pytest.mark.asyncio
async def test_revoking_a_grant_makes_the_call_ask_again(db_session):
    # سحب الإذن بيرجّعها سؤال
    gate = tp.ToolPermissions(db_session)
    await gate.ensure_tables()
    owner = _owner()
    args = {"fact": "بحب القهوة"}
    first = await gate.gate(owner_id=owner, tool_name="memory.remember", args=args)
    granted = await gate.decide(ask_id=first["ask_id"], choice="always")
    assert await gate.revoke(owner_id=owner, grant_id=granted["grant_id"]) is True
    after = await gate.gate(owner_id=owner, tool_name="memory.remember", args=args)
    assert after["verdict"] == tp.ASK


@pytest.mark.asyncio
async def test_denying_leaves_nothing_granted(db_session):
    # الرفض مابيسيبش إذن، والصف بيفضل في التاريخ
    gate = tp.ToolPermissions(db_session)
    await gate.ensure_tables()
    owner = _owner()
    args = {"fact": "بحب القهوة"}
    first = await gate.gate(owner_id=owner, tool_name="memory.remember", args=args)
    denied = await gate.decide(ask_id=first["ask_id"], choice="deny")
    assert denied["verdict"] == "denied"
    again = await gate.gate(owner_id=owner, tool_name="memory.remember", args=args)
    assert again["verdict"] == tp.ASK
    history = await gate.history(owner_id=owner, limit=10)
    assert any(row["kind"] == "denied" for row in history)


@pytest.mark.asyncio
async def test_the_owner_can_allow_deny_and_list_from_his_chat(db_session):
    # أوامر الشات: /allow و/deny و/pending (١٩ ديسمبر ٢٠٢٦)
    from app import permission_commands as pc

    gate = tp.ToolPermissions(db_session)
    await gate.ensure_tables()
    owner = _owner()
    args = {"recipient_id": "r1", "payload_digest": "d1"}

    first = await gate.gate(owner_id=owner, tool_name="telegram.send", args=args)
    answer = await pc.handle(db_session, owner_id=owner, body=f"/allow {first['ask_id']}")
    assert str(first["ask_id"]) in answer
    # «مرة واحدة» بتتستهلك عند أول استخدام، وبعدها بيسأل تاني
    assert (await gate.gate(owner_id=owner, tool_name="telegram.send",
                            args=args))["verdict"] == tp.RUN
    again = await gate.gate(owner_id=owner, tool_name="telegram.send", args=args)
    assert again["verdict"] == tp.ASK

    denied = await pc.handle(db_session, owner_id=owner, body=f"/deny {again['ask_id']}")
    assert str(again["ask_id"]) in denied
    listed = await pc.handle(db_session, owner_id=owner, body="/pending")
    assert isinstance(listed, str)
    # الكلام العادي مابيتحولش لأمر
    assert await pc.handle(db_session, owner_id=owner, body="صباح الخير") is None
    # رقم سؤال مش موجود بيرجّع رسالة، مش استثناء
    bad = await pc.handle(db_session, owner_id=owner, body="/allow 999999999")
    assert isinstance(bad, str) and bad
