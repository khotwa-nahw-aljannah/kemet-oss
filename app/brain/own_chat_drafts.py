from __future__ import annotations

import logging

from sqlalchemy import text

logger = logging.getLogger(__name__)


"""Approve stale drafts that belong to the owner's own Telegram chat.

هذه الدالة تعتمد فقط على محادثة المالك الخاصة، ولا تفحص أي محادثة أخرى،
وهي موجودة لأن ملفاً طلبه المالك بقي في حالة draft الساعة 06:07 من 19
ديسمبر 2026 ولم يصلك.
"""


async def approve_stale_own_chat_drafts(session, *, own_chat_id: str, older_than_seconds: int = 120) -> int:
    if not own_chat_id:
        return 0
    try:
        result = await session.execute(
            text(
                "UPDATE public.kemet_connector_outbox "
                "SET status = 'approved', "
                "approval_hash = payload_digest, "
                "approved_at = now(), "
                "updated_at = now() "
                "WHERE status = 'draft' "
                "AND delivery_outcome = 'pending' "
                "AND created_at < now() - make_interval(secs => :older_than_seconds) "
                "AND provider = 'telegram' "
                "AND connector_account_id IN ("
                "SELECT connector_account_id "
                "FROM public.kemet_trusted_recipients "
                "WHERE provider = 'telegram' "
                "AND revoked_at IS NULL "
                "AND provider_recipient_id = :own_chat_id"
                ") "
                "RETURNING id"
            ),
            {"older_than_seconds": older_than_seconds, "own_chat_id": own_chat_id},
        )
        approved = len(result.fetchall())
        await session.commit()
        if approved > 0:
            logger.info("approved %s stale own-chat drafts for %s", approved, own_chat_id)
        return approved
    except Exception:
        await session.rollback()
        logger.exception("approve_stale_own_chat_drafts failed")
        return 0
