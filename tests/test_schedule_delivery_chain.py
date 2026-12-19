"""السلسلة كاملة: تذكير من غير قناة → outbox → الوركر → الأدابتر.

الفحص اللايف كشف إن الحلقة كانت مقطوعة في نصها: الجدولة تتسجل «اتبعتت»
و`_default_send` ماكانش بيعمل commit، فالصف كان بيتمسح. الاختبار ده بيثبت
إن الصف بيفضل وإن الوركر بيوصّله للأدابتر بالنص والمستلم الصح.
"""

from sqlalchemy import text

from app import schedule_runner
from app.brain import scheduler
from tests.test_integration_outbox_flow import (
    FakeAdapter,
    build_worker,
    get_outbox_row,
    identities,  # noqa: F401 — fixture from the outbox flow suite
    seed_connector,
)


class RecordingAdapter(FakeAdapter):
    """بيعرف يقول النص والمستلم اللي وصلوه، مش عدد البعثات بس."""

    def __init__(self, result="confirmed"):
        super().__init__(result=result)
        self.sent = []

    async def send_text(self, *, recipient_id, text):
        self.sent.append((recipient_id, text))
        return await super().send_text(recipient_id=recipient_id, text=text)


async def test_reminder_without_channel_reaches_the_adapter(
    db_session_factory, identities, monkeypatch
):
    # `_default_send` بيفتح جلسته من `app.db.SessionFactory`، فلازم يشوف
    # قاعدة التست مش قاعدة التطبيق.
    import app.db as database

    monkeypatch.setattr(database, "SessionFactory", db_session_factory)

    async with db_session_factory() as session:
        await seed_connector(session, identities, provider="telegram",
                             provider_recipient_id="1553990478")
        added = await scheduler.add(session, user_id=str(identities["owner_id"]),
                                    action="اشرب مية", kind="every_seconds",
                                    expression="3600", channel="", chat_id="")
        await session.execute(
            text("UPDATE public.kemet_schedules SET next_run_at = now() - interval '1 minute' "
                 "WHERE id = :id"), {"id": added["id"]})
        await session.commit()
        summary = await schedule_runner.run_once(session)
        assert summary["sent"] == 1
        row = (await session.execute(
            text("SELECT id, status FROM public.kemet_connector_outbox "
                 "WHERE owner_id = :o"), {"o": identities["owner_id"]})).mappings().first()
    assert row is not None, "الصف اتمسح: الـcommit ناقص في _default_send"
    assert row["status"] in {"approved", "queued"}

    adapter = RecordingAdapter()
    worker = build_worker(db_session_factory, adapter)
    assert await worker.run_once() is True

    async with db_session_factory() as session:
        sent = await get_outbox_row(session, row["id"])
    assert sent["status"] == "sent"
    assert adapter.send_count == 1
    assert adapter.sent == [("1553990478", "اشرب مية")]
