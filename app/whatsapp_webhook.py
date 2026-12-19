from __future__ import annotations

import hashlib
import hmac
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import redact, timing
from app.brain.drafting import BrainService
from app.transcribe import needs_confirmation, transcribe_inbound_item


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks/whatsapp", tags=["whatsapp-webhook"])


def verify_meta_signature(
    *,
    raw_body: bytes,
    signature_header: str | None,
    app_secret: str,
) -> bool:
    if not signature_header or not signature_header.startswith("sha256="):
        return False

    supplied_digest = signature_header.removeprefix("sha256=").strip()
    if len(supplied_digest) != 64:
        return False

    expected_digest = hmac.new(
        app_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(expected_digest, supplied_digest)


def event_digest(raw_body: bytes) -> str:
    return hashlib.sha256(raw_body).hexdigest()


def status_event_type(status: str) -> str | None:
    mapping = {
        "sent": "sent",
        "delivered": "delivered",
        "read": "read",
        "failed": "failed",
    }
    return mapping.get(status.lower())


async def find_account(
    session: AsyncSession,
    phone_number_id: str,
) -> dict[str, Any] | None:
    result = await session.execute(
        text("""
            SELECT id, owner_id, provider, status
            FROM kemet_connector_accounts
            WHERE provider = 'whatsapp'
              AND external_account_id = :phone_number_id
              AND status = 'active'
            FOR SHARE
        """),
        {"phone_number_id": phone_number_id},
    )
    row = result.mappings().first()
    return dict(row) if row else None


async def insert_webhook_dedupe_record(
    session: AsyncSession,
    *,
    connector_account_id: Any,
    owner_id: Any,
    source_event_id: str,
    provider_message_id: str,
    event_type: str,
    payload_digest: str,
    provider_event_at: datetime | None = None,
) -> bool:
    result = await session.execute(
        text("""
            INSERT INTO kemet_connector_webhook_events (
                connector_account_id,
                owner_id,
                provider,
                source_event_id,
                provider_message_id,
                event_type,
                event_digest,
                payload_digest,
                received_at,
                provider_event_at
            )
            VALUES (
                :connector_account_id,
                :owner_id,
                'whatsapp',
                :source_event_id,
                :provider_message_id,
                :event_type,
                :payload_digest,
                :payload_digest,
                now(),
                CAST(:provider_event_at AS timestamptz)
            )
            ON CONFLICT (connector_account_id, source_event_id)
            DO NOTHING
            RETURNING id
        """),
        {
            "connector_account_id": connector_account_id,
            "owner_id": owner_id,
            "source_event_id": source_event_id,
            "provider_message_id": provider_message_id,
            "event_type": event_type,
            "payload_digest": payload_digest,
            "provider_event_at": provider_event_at,
        },
    )
    return result.first() is not None


def _parse_provider_timestamp(value: str) -> datetime | None:
    """
    Meta sends the status time as unix seconds in a string. It is the time the
    provider says the status happened, which is not the time we received it.
    """
    try:
        return datetime.fromtimestamp(int(value), tz=timezone.utc)
    except (TypeError, ValueError):
        return None


async def record_delivery_status(
    session: AsyncSession,
    *,
    connector_account_id: Any,
    owner_id: Any,
    provider_message_id: str,
    event_type: str,
    event_payload: dict[str, Any],
    occurred_at: datetime | None = None,
    source_event_id: str | None = None,
) -> bool:
    outbox_result = await session.execute(
        text("""
            SELECT id, owner_id, connector_account_id, provider,
                   delivery_outcome
            FROM kemet_connector_outbox
            WHERE provider = 'whatsapp'
              AND connector_account_id = :connector_account_id
              AND owner_id = :owner_id
              AND provider_message_id = :provider_message_id
            FOR UPDATE
        """),
        {
            "connector_account_id": connector_account_id,
            "owner_id": owner_id,
            "provider_message_id": provider_message_id,
        },
    )
    outbox = outbox_result.mappings().first()

    if outbox is None:
        return False

    payload_json = json.dumps(
        event_payload,
        ensure_ascii=False,
        sort_keys=True,
    )
    # kemet_delivery_events requires the account, a source event id and a
    # sha256 digest; the webhook path used to insert without them and every
    # status receipt failed on a NOT NULL violation.
    event_digest = hashlib.sha256(
        (
            f"{outbox['id']}:{event_type}:"
            f"{provider_message_id or ''}:{payload_json}"
        ).encode("utf-8")
    ).hexdigest()

    await session.execute(
        text("""
            INSERT INTO kemet_delivery_events (
                outbox_id,
                connector_account_id,
                owner_id,
                provider,
                source_event_id,
                event_digest,
                event_type,
                provider_message_id,
                event_payload,
                occurred_at,
                created_at
            )
            VALUES (
                :outbox_id,
                :connector_account_id,
                :owner_id,
                'whatsapp',
                :source_event_id,
                :event_digest,
                :event_type,
                :provider_message_id,
                CAST(:event_payload AS jsonb),
                COALESCE(CAST(:occurred_at AS timestamptz), now()),
                now()
            )
            ON CONFLICT (connector_account_id, source_event_id)
            DO NOTHING
        """),
        {
            "outbox_id": outbox["id"],
            "connector_account_id": outbox["connector_account_id"],
            "owner_id": owner_id,
            # The provider's own event identity when we have it. The status
            # loop derives one from account + message + status + time, so two
            # notifications that say the same thing at different times stay
            # two records instead of collapsing into one.
            "source_event_id": (
                source_event_id
                or f"whatsapp:{event_type}:{provider_message_id or ''}"
            ),
            "event_digest": event_digest,
            "event_type": event_type,
            "provider_message_id": provider_message_id,
            "event_payload": payload_json,
            "occurred_at": occurred_at,
        },
    )

    outcome_status = event_type

    # A confirmation arriving after a recorded failure is contradictory
    # evidence, not a correction: nobody can tell from the two notifications
    # which one is true. Flag the row for a person instead of letting either
    # side win. Deliberate default; reversing it means picking a winner.
    if outbox["delivery_outcome"] == "failed" and event_type in (
        "sent",
        "delivered",
        "read",
    ):
        await session.execute(
            text("""
                UPDATE kemet_connector_outbox
                SET status = 'manual_review',
                    delivery_outcome = 'manual_review',
                    last_delivery_error_code = 'ContradictoryDeliveryEvidence',
                    outcome_recorded_at = now(),
                    updated_at = now()
                WHERE id = :outbox_id
                  AND owner_id = :owner_id
                  AND connector_account_id = :connector_account_id
            """),
            {
                "outbox_id": outbox["id"],
                "owner_id": owner_id,
                "connector_account_id": connector_account_id,
            },
        )
        return True

    await session.execute(
        text("""
            UPDATE kemet_connector_outbox
            SET status = :status,
                delivery_outcome = :outcome,
                outcome_recorded_at = now(),
                updated_at = now()
            WHERE id = :outbox_id
              AND owner_id = :owner_id
              AND connector_account_id = :connector_account_id
              AND provider = 'whatsapp'
              AND provider_message_id = :provider_message_id
              AND delivery_outcome IN (
                  'pending',
                  'uncertain',
                  'sent',
                  'delivered',
                  'read',
                  'failed'
              )
              -- Delivery only moves forward. A delayed "sent" must not
              -- overwrite a "delivered", and a delayed "delivered" must not
              -- overwrite a "read". The event is still recorded either way.
              AND NOT (
                  (delivery_outcome IN ('delivered', 'read')
                   AND :outcome = 'sent')
                  OR (delivery_outcome = 'read' AND :outcome = 'delivered')
                  -- A confirmation is stronger evidence than a later
                  -- "failed": do not turn a delivered message into a failed
                  -- one on the strength of a late notification.
                  OR (delivery_outcome IN ('delivered', 'read')
                      AND :outcome = 'failed')
              )
        """),
        {
            "status": outcome_status,
            "outcome": outcome_status,
            "outbox_id": outbox["id"],
            "owner_id": owner_id,
            "connector_account_id": connector_account_id,
            "provider_message_id": provider_message_id,
        },
    )
    return True


async def process_whatsapp_statuses(
    session: AsyncSession,
    *,
    account: dict[str, Any],
    statuses: list[dict[str, Any]],
    raw_digest: str,
) -> dict[str, int]:
    counts = {
        "received": 0,
        "duplicates": 0,
        "recorded": 0,
        "unmatched": 0,
        "ignored": 0,
    }

    for status_item in statuses:
        provider_message_id = status_item.get("id")
        status = str(status_item.get("status", "")).lower()
        timestamp = str(status_item.get("timestamp", ""))
        recipient_id = str(status_item.get("recipient_id", ""))

        event_type = status_event_type(status)
        if not provider_message_id or not event_type or not timestamp:
            counts["ignored"] += 1
            continue

        # Meta status notifications have no independent event UUID.
        # Derive a stable event key from account + message + status + time.
        source_event_id = hashlib.sha256(
            (
                str(account["id"])
                + "|"
                + provider_message_id
                + "|"
                + status
                + "|"
                + timestamp
            ).encode("utf-8")
        ).hexdigest()

        inserted = await insert_webhook_dedupe_record(
            session,
            connector_account_id=account["id"],
            owner_id=account["owner_id"],
            source_event_id=source_event_id,
            provider_message_id=provider_message_id,
            event_type=event_type,
            payload_digest=raw_digest,
            provider_event_at=_parse_provider_timestamp(timestamp),
        )

        if not inserted:
            counts["duplicates"] += 1
            continue

        counts["received"] += 1
        recorded = await record_delivery_status(
            session,
            connector_account_id=account["id"],
            owner_id=account["owner_id"],
            provider_message_id=provider_message_id,
            event_type=event_type,
            event_payload={
                "status": status,
                "timestamp": timestamp,
                "recipient_id": recipient_id,
                "source": "meta_webhook",
            },
            occurred_at=_parse_provider_timestamp(timestamp),
            source_event_id=source_event_id,
        )

        if recorded:
            counts["recorded"] += 1
            await mark_webhook_event_state(
                session,
                connector_account_id=account["id"],
                source_event_id=source_event_id,
                processed=True,
            )
        else:
            counts["unmatched"] += 1
            await mark_webhook_event_state(
                session,
                connector_account_id=account["id"],
                source_event_id=source_event_id,
                processed=False,
                error="unmatched: no outbox row with this provider message id yet",
            )

    return counts


async def mark_webhook_event_state(
    session: AsyncSession,
    *,
    connector_account_id: Any,
    source_event_id: str,
    processed: bool,
    error: str | None = None,
) -> None:
    """
    Record what happened to a stored webhook event.

    Unmatched events used to look exactly like processed ones: the dedupe row
    was kept and processing_status stayed at its default. That made an event
    that arrived before the outbox row had a provider message ID permanently
    useless, because the provider's retry was then rejected as a duplicate.
    """
    await session.execute(
        text("""
            UPDATE kemet_connector_webhook_events
            SET processing_status = :status,
                processed_at = CASE
                    WHEN :status = 'processed' THEN now()
                    ELSE NULL
                END,
                last_error = CAST(:last_error AS text)
            WHERE connector_account_id = :connector_account_id
              AND source_event_id = :source_event_id
        """),
        {
            "status": "processed" if processed else "failed",
            "last_error": error,
            "connector_account_id": connector_account_id,
            "source_event_id": source_event_id,
        },
    )


async def replay_unmatched_whatsapp_events(
    session: AsyncSession,
    *,
    limit: int = 50,
) -> int:
    """
    Retry the stored provider events that could not be matched to an outbox
    message when they arrived.

    Only the events this module itself marked as unmatched are retried, so a
    processed event is never replayed. The delivery event insert is idempotent
    on (connector_account_id, source_event_id), so a replay cannot create a
    second delivery record for the same provider status.
    """
    result = await session.execute(
        text("""
            SELECT connector_account_id,
                   owner_id,
                   source_event_id,
                   provider_message_id,
                   event_type,
                   provider_event_at
            FROM kemet_connector_webhook_events
            WHERE provider = 'whatsapp'
              AND processing_status = 'failed'
              AND last_error LIKE 'unmatched%'
            ORDER BY received_at, id
            LIMIT :limit
        """),
        {"limit": limit},
    )

    replayed = 0
    for row in result.mappings().all():
        if not row["provider_message_id"] or not row["event_type"]:
            continue

        recorded = await record_delivery_status(
            session,
            connector_account_id=row["connector_account_id"],
            owner_id=row["owner_id"],
            provider_message_id=row["provider_message_id"],
            event_type=row["event_type"],
            event_payload={
                "status": row["event_type"],
                "source": "replay",
            },
            occurred_at=row["provider_event_at"],
            source_event_id=row["source_event_id"],
        )

        if recorded:
            await mark_webhook_event_state(
                session,
                connector_account_id=row["connector_account_id"],
                source_event_id=row["source_event_id"],
                processed=True,
            )
            replayed += 1

    return replayed


def get_runtime_dependencies(request: Request):
    session_factory = getattr(request.app.state, "session_factory", None)
    settings = getattr(request.app.state, "settings", None)
    app_secret = getattr(settings, "meta_app_secret", None) if settings else None

    if session_factory is None:
        raise HTTPException(
            status_code=503,
            detail="WhatsApp webhook is not configured.",
        )

    return session_factory, app_secret


async def _secret_candidates(
    request: Request, field: str, env_value: str | None
) -> list[str]:
    """The secrets this webhook may be signed or verified with: the ones
    saved on the settings screen, plus the environment value."""
    values: list[str] = []
    factory = getattr(request.app.state, "session_factory", None)
    settings_object = getattr(request.app.state, "settings", None)
    if factory is not None:
        try:
            from app.provider_credentials import ProviderCredentials

            async with factory() as session:
                values = await ProviderCredentials(
                    session, app_settings=settings_object
                ).candidates("whatsapp", field)
        except Exception as exc:
            logger.warning("saved webhook secrets unreadable: %s", type(exc).__name__)
    if env_value and env_value not in values:
        values.append(env_value)
    return values


INBOUND_MEDIA_TYPES = {"image", "document", "audio", "video", "sticker"}
INBOUND_MEDIA_LABELS = {
    "image": "[بعت صورة]",
    "document": "[بعت ملف]",
    "audio": "[بعت ملف صوتي]",
    "voice": "[بعت رسالة صوتية]",
    "video": "[بعت فيديو]",
    "sticker": "[بعت ملصق]",
}


async def process_whatsapp_inbound(
    session: AsyncSession,
    *,
    account: dict[str, Any],
    messages: list[dict[str, Any]],
    raw_digest: str,
    collected: list[dict[str, Any]] | None = None,
) -> dict[str, int]:
    """
    Record inbound WhatsApp messages.

    A free-form reply is only allowed inside the 24-hour service window that
    a user's own message opens, so the inbound message is both the opt-in
    record and the window start.

    ``collected`` is filled with the messages that were newly recorded and
    belong to a trusted recipient. The caller uses it to draft replies after
    this transaction has committed, so a model call never runs inside it.
    """
    counts = {
        "received": 0,
        "duplicates": 0,
        "recorded": 0,
        "unmatched": 0,
        "ignored": 0,
    }

    for item in messages:
        provider_message_id = str(item.get("id") or "")
        sender = str(item.get("from") or "")
        timestamp = str(item.get("timestamp") or "")

        if not provider_message_id or not sender:
            counts["ignored"] += 1
            continue

        counts["received"] += 1

        source_event_id = hashlib.sha256(
            (str(account["id"]) + "|inbound|" + provider_message_id).encode("utf-8")
        ).hexdigest()

        provider_event_at = _parse_provider_timestamp(timestamp)

        inserted = await insert_webhook_dedupe_record(
            session,
            connector_account_id=account["id"],
            owner_id=account["owner_id"],
            source_event_id=source_event_id,
            provider_message_id=provider_message_id,
            event_type="whatsapp.message.received",
            payload_digest=raw_digest,
            provider_event_at=provider_event_at,
        )

        if not inserted:
            counts["duplicates"] += 1
            continue

        counts["recorded"] += 1

        window_start = provider_event_at or datetime.now(timezone.utc)
        window_end = window_start + timedelta(hours=24)

        result = await session.execute(
            text("""
                UPDATE public.kemet_trusted_recipients
                SET
                    whatsapp_opt_in_at = :now,
                    whatsapp_opt_out_at = NULL,
                    service_window_expires_at = GREATEST(
                        COALESCE(
                            service_window_expires_at,
                            CAST(:now AS timestamptz)
                        ),
                        CAST(:window_end AS timestamptz)
                    ),
                    source_event_id = :source_event_id,
                    updated_at = NOW()
                WHERE connector_account_id = :connector_account_id
                  AND owner_id = :owner_id
                  AND provider = 'whatsapp'
                  AND provider_recipient_id = :sender
                  AND verified_at IS NOT NULL
                  AND revoked_at IS NULL
                RETURNING id
            """),
            {
                "now": window_start,
                "window_end": window_end,
                "source_event_id": source_event_id,
                "connector_account_id": account["id"],
                "owner_id": account["owner_id"],
                "sender": sender,
            },
        )

        matched = result.mappings().first()

        if matched is None:
            counts["unmatched"] += 1
            # Remember who wrote, so the owner can confirm "that is me".
            # Sender id only; the message text is not kept.
            try:
                from app.pending_contacts import record_pending

                async with session.begin_nested():
                    await record_pending(
                        session,
                        account={**account, "provider": "whatsapp"},
                        sender_id=sender,
                        display_name=None,
                    )
            except Exception as exc:
                logger.warning("pending contact not recorded: %s", type(exc).__name__)
            continue

        body = None
        message_kind = str(item.get("type") or "text")
        text_object = item.get("text")

        if isinstance(text_object, dict):
            body = text_object.get("body")

        # Media: record what the provider says arrived (type, mime, name,
        # caption). The file itself is not downloaded or stored yet, and
        # WhatsApp does not report a size in the webhook.
        media = {}
        media_object = item.get(message_kind)
        if message_kind in INBOUND_MEDIA_TYPES and isinstance(media_object, dict):
            body = media_object.get("caption") or None
            media = {
                "mime": media_object.get("mime_type"),
                "filename": media_object.get("filename"),
                "provider_media_id": media_object.get("id"),
            }
            if message_kind == "audio" and media_object.get("voice"):
                message_kind = "voice"

        await session.execute(
            text("""
                INSERT INTO public.kemet_inbound_messages (
                    owner_id,
                    connector_account_id,
                    recipient_id,
                    provider,
                    provider_message_id,
                    message_kind,
                    body,
                    media_mime,
                    media_filename,
                    provider_media_id,
                    provider_event_at,
                    created_at
                )
                VALUES (
                    :owner_id,
                    :connector_account_id,
                    :recipient_id,
                    'whatsapp',
                    :provider_message_id,
                    :message_kind,
                    :body,
                    :media_mime,
                    :media_filename,
                    :provider_media_id,
                    CAST(:provider_event_at AS timestamptz),
                    COALESCE(
                        CAST(:provider_event_at AS timestamptz),
                        now()
                    )
                )
                ON CONFLICT (connector_account_id, provider_message_id)
                DO NOTHING
            """),
            {
                "owner_id": account["owner_id"],
                "connector_account_id": account["id"],
                "recipient_id": matched["id"],
                "provider_message_id": provider_message_id,
                "message_kind": message_kind,
                "body": body,
                "media_mime": media.get("mime"),
                "media_filename": media.get("filename"),
                "provider_media_id": media.get("provider_media_id"),
                "provider_event_at": window_start,
            },
        )

        if collected is not None:
            collected.append(
                {
                    "account": account,
                    "recipient_id": matched["id"],
                    "provider_message_id": provider_message_id,
                    "inbound_text": body
                    or (
                        INBOUND_MEDIA_LABELS.get(message_kind, "")
                        if media
                        else ""
                    ),
                    "provider": "whatsapp",
                    "message_kind": message_kind,
                    "media_ref": media.get("provider_media_id"),
                }
            )

    return counts


async def draft_replies_for_inbound(
    session_factory: async_sessionmaker,
    *,
    settings: Any,
    items: list[dict[str, Any]],
) -> dict[str, int]:
    """
    Draft one reply per newly recorded inbound message.

    Each draft is a normal outbox draft: it waits for the owner's approval
    and never leaves on its own. With no model key configured this returns
    "disabled" counts and writes nothing.
    """
    counts = {"drafted": 0, "skipped": 0, "disabled": 0, "failed": 0}

    for item in items:
        # A voice note is transcribed first so the brain answers what was
        # said. Any failure keeps the "[voice message]" label.
        try:
            await transcribe_inbound_item(
                session_factory, settings=settings, item=item
            )
        except Exception as exc:
            logger.warning("voice transcription skipped: %s", type(exc).__name__)
        # تحويل الصوت بيغلط، فكلمة اتسمعت غلط ماينفعش تشغّل سويتش ولا مهمة
        # ولا تاخد رد تلقائي: النص الجاي من تحويل صوت بيروح للمسودة العادية
        # اللي بتستنى موافقة صاحب الحساب.
        confirm_first = needs_confirmation(item)

        # طلب أداة واضح («الساعة كام» / «احسب …» / «ابحث عن …»): بيتنفّذ على
        # طول من محرك الأدوات الحقيقي وبيرجع جوابه، بدل ما الموديل يخمّن.
        # كل أدوات المسار ده قراءة بس، ومابيتنفّذش على نص جاي من تحويل صوت.
        if not confirm_first:
            try:
                from app import tool_intent

                tool_reply = await tool_intent.handle(
                    str(item.get("inbound_text") or "")
                )
            except Exception as exc:  # أداة واقعة مايوقفش الرسالة
                tool_reply = None
                logger.warning("tool intent skipped: %s", type(exc).__name__)
            if tool_reply:
                async with session_factory() as session:
                    service = BrainService(session, settings=settings)
                    draft = await service._create_draft(
                        owner_id=item["account"]["owner_id"],
                        connector_account_id=item["account"]["id"],
                        recipient_id=item["recipient_id"],
                        provider=str(item.get("provider", "whatsapp")),
                        text_body=tool_reply,
                        idempotency_key=(
                            f"tool:{item.get('provider', 'whatsapp')}:"
                            f"{item['recipient_id']}:{item['provider_message_id']}"
                        ),
                    )
                    if draft.get("status") != "failed":
                        await service._auto_approve_own_chat(
                            draft, recipient_id=item["recipient_id"]
                        )
                counts["drafted"] += 1
                continue
        # أوامر تصحيح الذاكرة («صحّح: قديم → جديد» / «انسى كذا»): بتتنفّذ على
        # طول وبيرجع القسيمة نفسها، بدل ما الموديل يخمّن. مش على نص جاي من
        # تحويل صوت — التحويل بيغلط، ومسح ذاكرة على كلمة اتسمعت غلط ممنوع.
        if not confirm_first:
            try:
                from app.brain import memory_commands

                command = memory_commands.parse(str(item.get("inbound_text") or ""))
                memory_reply = None
                if command:
                    async with session_factory() as session:
                        memory_reply = await memory_commands.apply(
                            session, str(item["account"]["owner_id"]), command)
                if memory_reply:
                    async with session_factory() as session:
                        service = BrainService(session, settings=settings)
                        draft = await service._create_draft(
                            owner_id=item["account"]["owner_id"],
                            connector_account_id=item["account"]["id"],
                            recipient_id=item["recipient_id"],
                            provider=str(item.get("provider", "whatsapp")),
                            text_body=memory_reply,
                            idempotency_key=(
                                f"memory:{item.get('provider', 'whatsapp')}:"
                                f"{item['recipient_id']}:{item['provider_message_id']}"
                            ),
                        )
                        if draft.get("status") != "failed":
                            await service._auto_approve_own_chat(
                                draft, recipient_id=item["recipient_id"]
                            )
                    counts["drafted"] += 1
                    continue
            except Exception as exc:  # noqa: BLE001 — أمر ذاكرة مايوقفش الويب هوك
                logger.warning("memory command skipped: %s", redact.scrub(exc))

        # «بلاش متابعة» and «فعّل المتابعة» are answered here, before the
        # brain: they are a switch, not a question, and the reply is fixed.
        try:
            from app import study_followup

            switch_reply = None
            if not confirm_first:
                async with session_factory() as session:
                    switch_reply = await study_followup.apply_control(
                        session,
                        str(item.get("provider", "whatsapp")),
                        str(item["recipient_id"]),
                        str(item.get("inbound_text") or ""),
                    )
            if switch_reply:
                async with session_factory() as session:
                    service = BrainService(session, settings=settings)
                    draft = await service._create_draft(
                        owner_id=item["account"]["owner_id"],
                        connector_account_id=item["account"]["id"],
                        recipient_id=item["recipient_id"],
                        provider=str(item.get("provider", "whatsapp")),
                        text_body=switch_reply,
                        idempotency_key=(
                            f"switch:{item.get('provider', 'whatsapp')}:"
                            f"{item['recipient_id']}:{item['provider_message_id']}"
                        ),
                    )
                    if draft.get("status") != "failed":
                        await service._auto_approve_own_chat(
                            draft, recipient_id=item["recipient_id"]
                        )
                counts["drafted"] += 1
                continue
        except Exception as exc:  # a switch must never fail the webhook
            logger.warning("follow-up switch skipped: %s", redact.scrub(exc))
        # «جهزلي مراجعة على الفقه» is a job, not a question: it is stored and
        # answered once when it is ready. «إلغاء» drops it. A plain message
        # from him changes nothing here.
        try:
            from app import study_task, student_memory

            # نص التحويل مايفتحش مهمة ولا يلغيها: الطلب بيتقرا من كلام مكتوب بس.
            inbound_text = "" if confirm_first else str(item.get("inbound_text") or "")
            job_reply = None
            if study_task.cancel_request(inbound_text):
                async with session_factory() as session:
                    key = student_memory.student_key(
                        str(item.get("provider", "whatsapp")),
                        str(item["recipient_id"]),
                    )
                    if await study_task.cancel(session, key):
                        job_reply = study_task.CANCEL_LINE
            else:
                topic = study_task.review_request(inbound_text)
                if topic:
                    async with session_factory() as session:
                        key = student_memory.student_key(
                            str(item.get("provider", "whatsapp")),
                            str(item["recipient_id"]),
                        )
                        started = await study_task.start(
                            session, student_key=key, topic=topic
                        )
                        job_reply = (
                            study_task.ACK_LINE if started else study_task.ALREADY_LINE
                        )
            if job_reply:
                async with session_factory() as session:
                    service = BrainService(session, settings=settings)
                    draft = await service._create_draft(
                        owner_id=item["account"]["owner_id"],
                        connector_account_id=item["account"]["id"],
                        recipient_id=item["recipient_id"],
                        provider=str(item.get("provider", "whatsapp")),
                        text_body=job_reply,
                        idempotency_key=(
                            f"task-ack:{item.get('provider', 'whatsapp')}:"
                            f"{item['recipient_id']}:{item['provider_message_id']}"
                        ),
                    )
                    if draft.get("status") != "failed":
                        await service._auto_approve_own_chat(
                            draft, recipient_id=item["recipient_id"]
                        )
                counts["drafted"] += 1
                continue
        except Exception as exc:  # a job request must never fail the webhook
            logger.warning("study task skipped: %s", redact.scrub(exc))
        try:
            async with session_factory() as session:
                result = await BrainService(
                    session,
                    settings=settings,
                ).draft_for_inbound(
                    account=item["account"],
                    recipient_id=item["recipient_id"],
                    inbound_text=item.get("inbound_text"),
                    provider_message_id=item["provider_message_id"],
                    provider=item.get("provider", "whatsapp"),
                )
        except Exception as exc:  # never fail the webhook for a draft
            logger.warning("drafting inbound reply failed: %s", redact.scrub(exc))
            counts["failed"] += 1
            continue

        status = str(result.get("status", "failed"))
        counts[status if status in counts else "failed"] += 1

    return counts


@router.get("")
async def verify_whatsapp_webhook(request: Request) -> Response:
    """
    Meta's callback URL verification handshake.

    Meta calls this once when the callback URL is saved and again when the
    verify token changes. It must answer with the challenge value exactly.
    """
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge", "")

    settings_object = getattr(request.app.state, "settings", None)
    env_expected = (
        getattr(settings_object, "meta_verify_token", None)
        if settings_object is not None
        else None
    )
    expected_values = await _secret_candidates(
        request, "verify_token", env_expected
    )
    expected = expected_values[0] if expected_values else None

    if mode != "subscribe":
        raise HTTPException(
            status_code=400,
            detail="Unsupported verification mode.",
        )

    if not expected:
        raise HTTPException(
            status_code=503,
            detail="KEMET_META_VERIFY_TOKEN is not configured.",
        )

    if not token or not any(
        hmac.compare_digest(str(token), str(candidate))
        for candidate in expected_values
    ):
        raise HTTPException(
            status_code=403,
            detail="Verification token mismatch.",
        )

    return Response(content=challenge, media_type="text/plain")


@router.post("")
async def whatsapp_status_webhook(request: Request) -> Response:
    # The wait from this request arriving to the turn existing is a stage.
    timing.mark_arrival()

    # Read raw bytes first. Do not parse JSON or write to the database
    # until Meta's HMAC signature has been verified.
    raw_body = await request.body()
    signature = request.headers.get("X-Hub-Signature-256")

    session_factory, env_app_secret = get_runtime_dependencies(request)

    app_secrets = await _secret_candidates(request, "app_secret", env_app_secret)
    if not app_secrets:
        raise HTTPException(
            status_code=503,
            detail="WhatsApp webhook is not configured.",
        )

    if not any(
        verify_meta_signature(
            raw_body=raw_body,
            signature_header=signature,
            app_secret=candidate,
        )
        for candidate in app_secrets
    ):
        raise HTTPException(status_code=401, detail="Invalid Meta signature.")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise HTTPException(status_code=400, detail="Invalid webhook JSON.")

    if payload.get("object") != "whatsapp_business_account":
        raise HTTPException(status_code=400, detail="Unexpected webhook object.")

    raw_digest = event_digest(raw_body)
    totals = {
        "received": 0,
        "duplicates": 0,
        "recorded": 0,
        "unmatched": 0,
        "ignored": 0,
    }
    inbound_to_draft: list[dict[str, Any]] = []

    async with session_factory() as session:
        async with session.begin():
            for entry in payload.get("entry", []):
                for change in entry.get("changes", []):
                    # One change that cannot be read must not take the batch
                    # down with it: Meta delivered the siblings correctly, and
                    # rolling the whole transaction back loses messages it did
                    # send. Each change gets its own savepoint, and a change
                    # that fails leaves the batch standing.
                    drafted_here: list[dict[str, Any]] = []
                    # Counted per change and merged into the totals only after
                    # the savepoint commits. A change that fails rolls its rows
                    # back, so its counts must not survive either.
                    change_totals: dict[str, int] = {}
                    try:
                        async with session.begin_nested():
                            value = change.get("value") or {}
                            if not isinstance(value, dict):
                                raise ValueError("webhook change value is not an object")
                            metadata = value.get("metadata") or {}
                            phone_number_id = metadata.get("phone_number_id")

                            if not phone_number_id:
                                continue

                            account = await find_account(session, str(phone_number_id))
                            if account is None:
                                # Unknown or disabled account: do not associate
                                # provider evidence with another KEMET owner.
                                continue

                            statuses = value.get("statuses") or []
                            result = await process_whatsapp_statuses(
                                session,
                                account=account,
                                statuses=statuses,
                                raw_digest=raw_digest,
                            )
                            for key, count in result.items():
                                change_totals[key] = change_totals.get(key, 0) + count

                            inbound = value.get("messages") or []
                            if inbound:
                                inbound_result = await process_whatsapp_inbound(
                                    session,
                                    account=account,
                                    messages=inbound,
                                    raw_digest=raw_digest,
                                    collected=drafted_here,
                                )
                                for key, count in inbound_result.items():
                                    change_totals[key] = (
                                        change_totals.get(key, 0) + count
                                    )
                    except Exception as exc:
                        # Counted, logged, and never re-raised: the batch still
                        # answers 200 so Meta stops resending it.
                        logger.warning(
                            "webhook change skipped: %s", redact.scrub(exc)
                        )
                        totals["ignored"] += 1
                        continue
                    for key, count in change_totals.items():
                        totals[key] += count
                    inbound_to_draft.extend(drafted_here)

    # Drafting happens after the inbound rows are committed, in its own
    # session. Meta gets its 200 on time, a slow model never holds the
    # webhook transaction open, and a drafting failure cannot lose the
    # message that was just recorded.
    draft_counts = {"drafted": 0, "skipped": 0, "disabled": 0, "failed": 0}
    if inbound_to_draft:
        settings_object = getattr(request.app.state, "settings", None)
        draft_counts = await draft_replies_for_inbound(
            session_factory,
            settings=settings_object,
            items=inbound_to_draft,
        )

    return Response(
        content=json.dumps(
            {"ok": True, "counts": totals, "drafting": draft_counts}
        ),
        media_type="application/json",
        status_code=200,
    )