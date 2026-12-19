"""# وحدة تسليم التطبيق"""
from sqlalchemy import text
from app.outbox_repository import OutboxConflict, OutboxError, OutboxNotFound, OutboxRepository
from app.media import media_payload

async def enqueue_built_app(session, *, owner_id, record: dict, caption: str) -> dict | None:
    """# استخراج معرف المتلقي والمحول"""
    row = (await session.execute(
        # العمود اسمه id، مش recipient_id: الاستعلام القديم كان بيقع
        # بـUndefinedColumnError، والخطأ كان بيتلقّى ويرجّع None، فالملف
        # ماكانش بيوصل تيليجرام أبدًا. (١٩ ديسمبر ٢٠٢٦)
        text("SELECT connector_account_id, id AS recipient_id FROM public.kemet_trusted_recipients WHERE owner_id = :owner_id AND provider = 'telegram' AND revoked_at IS NULL ORDER BY created_at DESC LIMIT 1"),
        {"owner_id": owner_id}
    )).mappings().first()
    if not row:
        return None
    try:
        return await OutboxRepository(session).create_draft(
            owner_id=owner_id,
            connector_account_id=row["connector_account_id"],
            recipient_id=row["recipient_id"],
            provider="telegram",
            message_kind="document",
            payload=media_payload(record, caption),
            idempotency_key=f"app-build:{record['id']}"
        )
    except (OutboxConflict, OutboxError, OutboxNotFound, ValueError, KeyError):
        await session.rollback()
        return None