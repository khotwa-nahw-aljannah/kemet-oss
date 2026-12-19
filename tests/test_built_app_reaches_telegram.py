"""A built app file reaches Ahmed on Telegram as a document.

قرار الوالد ١٩ ديسمبر ٢٠٢٦: المرحلة الأولى ملف HTML واحد يتبعت لأحمد على
تيليجرام كملف يفتحه من موبايله. المسار موجود (create_draft بحالة draft ←
outbox_worker._send_media ← sendDocument)؛ الناقص هو الطلب نفسه.
"""

import pytest

from app.brain import app_delivery


class _Result:
    def __init__(self, row):
        self._row = row

    def mappings(self):
        return self

    def first(self):
        return self._row


class _Session:
    """جلسة وهمية: بترجّع صف المستلم أو لا شيء."""

    def __init__(self, recipient):
        self.recipient = recipient
        self.calls = []
        self.rolled_back = False

    async def execute(self, statement, params=None):
        self.calls.append(str(statement))
        return _Result(self.recipient)

    async def rollback(self):
        # خطأ SQL بيسب المعاملة مقفولة، والـrollback بيرجّعها صالحة.
        self.rolled_back = True


@pytest.fixture
def record():
    return {"id": "11111111-2222-3333-4444-555555555555",
            "filename": "app.html", "mime_type": "text/html",
            "sha256": "a" * 64, "byte_size": 2048}


async def test_no_telegram_recipient_means_no_draft(monkeypatch):
    created = []

    async def fake_create(self, **kwargs):
        created.append(kwargs)
        return {"id": "row"}

    monkeypatch.setattr(app_delivery.OutboxRepository, "create_draft", fake_create)
    session = _Session(recipient=None)

    result = await app_delivery.enqueue_built_app(
        session, owner_id="owner-1", record={"id": "m-1", "filename": "app.html",
                                             "mime_type": "text/html", "sha256": "a" * 64},
        caption="ده التطبيق.",
    )

    assert result is None
    assert created == []


async def test_a_telegram_recipient_gets_a_document_draft(monkeypatch, record):
    created = []

    async def fake_create(self, **kwargs):
        created.append(kwargs)
        return {"id": "row-1", **kwargs}

    monkeypatch.setattr(app_delivery.OutboxRepository, "create_draft", fake_create)
    session = _Session(recipient={"connector_account_id": "acct-1", "recipient_id": "rcpt-1"})

    result = await app_delivery.enqueue_built_app(
        session, owner_id="owner-1", record=record, caption="ده التطبيق."
    )

    assert result is not None
    assert len(created) == 1
    kwargs = created[0]
    assert kwargs["provider"] == "telegram"
    assert kwargs["message_kind"] == "document"
    assert kwargs["payload"]["media_id"] == record["id"]
    assert kwargs["connector_account_id"] == "acct-1"
    assert kwargs["recipient_id"] == "rcpt-1"
    assert kwargs["idempotency_key"] == f"app-build:{record['id']}"


async def test_a_failing_outbox_never_breaks_the_build(monkeypatch, record):
    async def boom(self, **kwargs):
        raise app_delivery.OutboxConflict("nope")

    monkeypatch.setattr(app_delivery.OutboxRepository, "create_draft", boom)
    session = _Session(recipient={"connector_account_id": "acct-1", "recipient_id": "rcpt-1"})

    assert await app_delivery.enqueue_built_app(
        session, owner_id="owner-1", record=record, caption="ده التطبيق."
    ) is None
    assert session.rolled_back is True


def test_the_app_turn_queues_the_file_for_telegram():
    import inspect

    from app.brain import drafting

    source = inspect.getsource(drafting.BrainService._app_build_answer_in_app)
    assert "app_delivery.enqueue_built_app(" in source


async def test_a_failed_insert_rolls_back_so_the_session_still_works(monkeypatch, record):
    """خطأ SQL بيسب المعاملة مقفولة، وكل كتابة بعده بتفشل بـInFailedSQLTransaction."""
    import inspect

    source = inspect.getsource(app_delivery.enqueue_built_app)
    except_block = source[source.index("except (OutboxConflict"):]
    assert "await session.rollback()" in except_block


def test_the_file_is_committed_before_the_telegram_step():
    """خطأ في الإرسال مايضيّعش الملف: الحفظ بيتم الأول، والإرسال بعده."""
    import inspect

    from app.brain import drafting

    source = inspect.getsource(drafting.BrainService._app_build_answer_in_app)
    commit_at = source.index("await self.session.commit()")
    queue_at = source.index("app_delivery.enqueue_built_app(")
    assert commit_at < queue_at
    assert "await self.session.rollback()" in source
