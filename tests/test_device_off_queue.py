"""البند ٤: الجهاز مقفول — إيه اللي بيفضل شغال وإيه اللي بيستنى.

المعمار اللي بيتحقق هنا:

- السيرفر شغال دايمًا: بيستقبل، بيسجل، بيقرا ذاكرة السيرفر، بيصيغ، بيبعت.
  مفيش جزء من ده محتاج جهاز أحمد يكون مفتوح.
- اللي محتاج الجهاز بيتسجل في طابور، والسيرفر بيقوله سطر صريح بدل ما يدّعي
  إنه عمله. لما جهاز يفتح بيسحب (claim) وينفّذ ويرجّع (complete).
- الطلب ليه صلاحية: طلب فات وقته بيتقفل «expired» ومايتنفذش على حال قديم.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from sqlalchemy import text

from kemet_ext import device_queue

OWNER = uuid.UUID("55555555-5555-5555-5555-555555555555")


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


async def test_a_private_memory_request_waits_and_says_so(db_session):
    request = await device_queue.enqueue(
        db_session, OWNER, "private_memory", {"query": "سلمى"}
    )
    assert request["line"] == device_queue.WAITING_LINES["private_memory"]
    assert await device_queue.waiting_count(db_session, OWNER) == 1
    # لسه مش منفّذ: النتيجة None، والسطر بيقول الحقيقة.
    assert await device_queue.result_for(db_session, request["id"]) == {
        "status": "pending", "result": None,
    }


async def test_the_device_claims_it_runs_it_and_returns_the_result(db_session):
    request = await device_queue.enqueue(
        db_session, OWNER, "private_memory", {"query": "سلمى"}
    )
    claimed = await device_queue.claim(db_session, OWNER, device_id="laptop")
    assert [item["id"] for item in claimed] == [request["id"]]
    assert claimed[0]["payload"] == {"query": "سلمى"}

    # طلب مسحوب مايتسحبش تاني من جهاز تاني.
    assert await device_queue.claim(db_session, OWNER, device_id="phone") == []

    done = await device_queue.complete(
        db_session, request["id"], {"answer": "بنت خالتي، بتراجع كيمياء"}
    )
    assert done is True
    stored = await device_queue.result_for(db_session, request["id"])
    assert stored["status"] == "done"
    assert stored["result"]["answer"].startswith("بنت خالتي")
    assert await device_queue.waiting_count(db_session, OWNER) == 0


async def test_an_expired_request_is_not_run_on_a_stale_state(db_session):
    request = await device_queue.enqueue(
        db_session, OWNER, "private_memory", {"query": "قديم"}, ttl_minutes=5
    )
    await db_session.execute(
        text(
            "UPDATE public.kemet_device_queue SET expires_at = :past WHERE id = :id"
        ),
        {"past": datetime.now(timezone.utc) - timedelta(minutes=1), "id": request["id"]},
    )
    await db_session.commit()

    assert await device_queue.claim(db_session, OWNER) == []
    assert await device_queue.waiting_count(db_session, OWNER) == 0
    stored = await device_queue.result_for(db_session, request["id"])
    assert stored["status"] == "expired"


async def test_the_queue_is_per_owner(db_session):
    other = uuid.uuid4()
    await device_queue.enqueue(db_session, OWNER, "device_action", {"do": "افتح المتصفح"})
    assert await device_queue.waiting_count(db_session, other) == 0
    assert await device_queue.claim(db_session, other) == []


async def test_an_unknown_kind_is_refused(db_session):
    with pytest.raises(device_queue.QueueError):
        await device_queue.enqueue(db_session, OWNER, "whatever", {})


def test_every_kind_has_a_line_that_says_the_truth():
    """السطر لازم يقول إنها مستنية، مش إنها اتعملت."""
    for kind in device_queue.KINDS:
        line = device_queue.waiting_line(kind)
        assert line
        assert "افتح" in line or "مفتوح" in line
