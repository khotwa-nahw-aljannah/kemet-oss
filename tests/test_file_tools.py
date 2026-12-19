"""كتابة ملف وتسليمه: من النداء لحد صف الـoutbox اللي بينتظر موافقة صاحب الحساب."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text

from app import file_tools, tool_context, tool_executor

CHAT_ID = "424242"


async def _seed(db_session, owner_id) -> tuple[uuid.UUID, uuid.UUID]:
    await db_session.execute(
        text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner_id})
    account_id = uuid.uuid4()
    await db_session.execute(
        text(
            "INSERT INTO kemet_connector_accounts "
            "(id, owner_id, provider, external_account_id, display_name, credential_ref) "
            "VALUES (:id, :owner, 'telegram', :external, 'kemet bot', 'vault:kemet-telegram')"
        ),
        {"id": account_id, "owner": owner_id,
         "external": f"bot-{uuid.uuid4().hex[:8]}"},
    )
    recipient_id = uuid.uuid4()
    await db_session.execute(
        text(
            "INSERT INTO kemet_trusted_recipients "
            "(id, owner_id, connector_account_id, provider, provider_recipient_id, "
            " display_name, verified_at) "
            "VALUES (:id, :owner, :account, 'telegram', :chat, 'أحمد', now())"
        ),
        {"id": recipient_id, "owner": owner_id, "account": account_id, "chat": CHAT_ID},
    )
    await db_session.commit()
    return account_id, recipient_id


@pytest.fixture()
def own_chat(monkeypatch, tmp_path):
    from app.config import settings

    monkeypatch.setattr(settings, "auto_reply_chat_id", CHAT_ID, raising=False)
    monkeypatch.setattr(settings, "data_dir", str(tmp_path), raising=False)
    return CHAT_ID


async def test_a_csv_file_becomes_a_draft_waiting_for_approval(
    db_session, own_chat
):
    owner = uuid.uuid4()
    await _seed(db_session, owner)

    result = await file_tools.write_file(
        db_session, owner_id=owner, name="درجاتي.csv",
        content="المادة,الدرجة\nرياضة,18\nكيمياء,19\n", caption="درجاتي")
    await db_session.commit()

    assert result["filename"] == "درجاتي.csv"
    assert result["mime_type"] == "text/csv"
    assert result["status"] == "draft"

    media = (
        await db_session.execute(
            text("SELECT kind, mime_type, filename, byte_size FROM kemet_media_files "
                 "WHERE id = :id"), {"id": uuid.UUID(result["media_id"])})
    ).mappings().one()
    assert media["kind"] == "document"
    assert media["mime_type"] == "text/csv"
    assert media["byte_size"] > 0

    row = (
        await db_session.execute(
            text("SELECT message_kind, status, payload, delivery_outcome "
                 "FROM kemet_connector_outbox WHERE id = :id"),
            {"id": uuid.UUID(result["outbox_id"])})
    ).mappings().one()
    assert row["message_kind"] == "document"
    assert row["status"] == "draft"
    assert row["delivery_outcome"] == "pending"
    assert row["payload"]["media_id"] == result["media_id"]
    assert row["payload"]["filename"] == "درجاتي.csv"
    assert row["payload"]["caption"] == "درجاتي"


async def test_the_owner_can_approve_the_draft_and_only_then_it_is_sendable(
    db_session, own_chat
):
    from app.outbox_repository import OutboxRepository

    owner = uuid.uuid4()
    await _seed(db_session, owner)
    result = await file_tools.write_file(
        db_session, owner_id=owner, name="خطة.md",
        content="# خطة\n- رياضة\n- كيمياء\n")
    await db_session.commit()

    approved = await OutboxRepository(db_session).approve(
        owner_id=owner,
        outbox_id=uuid.UUID(result["outbox_id"]),
        expected_payload_digest=result["payload_digest"],
    )

    assert approved["status"] == "approved"
    assert approved["approved_at"] is not None


async def test_without_a_registered_private_chat_the_file_is_not_written(
    db_session, monkeypatch, tmp_path
):
    from app.config import settings

    monkeypatch.setattr(settings, "auto_reply_chat_id", "", raising=False)
    monkeypatch.setattr(settings, "data_dir", str(tmp_path), raising=False)
    owner = uuid.uuid4()
    await _seed(db_session, owner)

    with pytest.raises(file_tools.FileRefused) as error:
        await file_tools.write_file(db_session, owner_id=owner, name="x.txt",
                                    content="حاجة")

    assert "شات خاص" in str(error.value)


async def test_an_untrusted_chat_is_refused(db_session, monkeypatch, tmp_path):
    from app.config import settings

    monkeypatch.setattr(settings, "auto_reply_chat_id", "999999", raising=False)
    monkeypatch.setattr(settings, "data_dir", str(tmp_path), raising=False)
    owner = uuid.uuid4()
    await _seed(db_session, owner)

    with pytest.raises(file_tools.FileRefused) as error:
        await file_tools.write_file(db_session, owner_id=owner, name="x.txt",
                                    content="حاجة")

    assert "موثوق" in str(error.value)


def test_only_text_formats_are_written():
    with pytest.raises(file_tools.FileRefused):
        file_tools.build_file("برنامج.exe", "محتوى")

    with pytest.raises(file_tools.FileRefused):
        file_tools.build_file("../خارج.txt", "محتوى")


def test_empty_or_huge_content_is_refused():
    with pytest.raises(file_tools.FileRefused):
        file_tools.build_file("x.txt", "   ")

    with pytest.raises(file_tools.FileRefused):
        file_tools.build_file("x.txt", "ا" * (file_tools.MAX_CHARS + 1))


def test_a_name_without_an_extension_gets_txt():
    name, mime, data = file_tools.build_file("ملاحظات", "سطر")

    assert name == "ملاحظات.txt"
    assert mime == "text/plain"
    assert data == "سطر".encode("utf-8")


async def test_the_tool_writes_the_file_and_reports_that_it_waits_for_approval(
    db_session, db_session_factory, monkeypatch, own_chat
):
    from app import db as db_module

    owner = uuid.uuid4()
    await _seed(db_session, owner)
    await db_session.commit()

    class _Factory:
        def __call__(self):
            session = db_session

            class _Context:
                async def __aenter__(self_inner):
                    return session

                async def __aexit__(self_inner, *exc):
                    return False

            return _Context()

    monkeypatch.setattr(db_module, "SessionFactory", _Factory())
    tool_context.set_current(user_id=str(owner), channel="telegram", chat_id=CHAT_ID)
    try:
        result = await tool_executor.execute(
            "files.write",
            {"name": "ملاحظات.txt", "content": "افتح الدرس وراجع مثالين."})
    finally:
        tool_context.clear()

    assert result["ok"] is True
    assert result["needs_approval"] is True
    assert result["status"] == "draft"
    assert "موافقتك" in result["text"]
    row = (
        await db_session.execute(
            text("SELECT message_kind FROM kemet_connector_outbox WHERE id = :id"),
            {"id": uuid.UUID(result["outbox_id"])})
    ).mappings().one()
    assert row["message_kind"] == "document"


def test_the_tool_is_registered():
    catalogue = {item["name"]: item for item in tool_executor.catalogue()}

    assert catalogue["files.write"]["read_only"] is True
