from __future__ import annotations

import hashlib
import hmac
import json
import time
import logging
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import timing
from app.config import settings
from app.db import get_session
from app.transcribe import transcribe_inbound_item


router = APIRouter(prefix="/webhooks/telegram", tags=["telegram-webhook"])


def verify_telegram_secret(
    *,
    supplied_secret: str | None,
    expected_secret: str | None,
) -> None:
    if not expected_secret:
        raise HTTPException(
            status_code=503,
            detail="Telegram webhook secret is not configured.",
        )

    if not supplied_secret or not hmac.compare_digest(
        supplied_secret.encode("utf-8"),
        expected_secret.encode("utf-8"),
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid Telegram webhook secret.",
        )


def canonical_digest(payload: dict[str, Any]) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def extract_media(message: dict[str, Any]) -> dict[str, Any] | None:
    """Type, size and name of an attached file. The file is not downloaded."""
    photo = message.get("photo")
    if isinstance(photo, list) and photo and isinstance(photo[-1], dict):
        biggest = photo[-1]
        return {
            "kind": "image",
            "file_id": biggest.get("file_id"),
            "byte_size": biggest.get("file_size"),
            "mime_type": "image/jpeg",
            "filename": None,
        }

    for field, kind in (
        ("voice", "voice"),
        ("audio", "audio"),
        ("document", "document"),
        ("video", "video"),
        ("video_note", "video"),
        ("sticker", "sticker"),
    ):
        obj = message.get(field)
        if isinstance(obj, dict):
            return {
                "kind": kind,
                "file_id": obj.get("file_id"),
                "byte_size": obj.get("file_size"),
                "mime_type": obj.get("mime_type"),
                "filename": obj.get("file_name"),
            }
    return None


def extract_message(update: dict[str, Any]) -> dict[str, Any] | None:
    message = (
        update.get("message")
        or update.get("edited_message")
        or update.get("channel_post")
        or update.get("edited_channel_post")
    )

    if not isinstance(message, dict):
        return None

    chat = message.get("chat")
    sender = message.get("from")

    if not isinstance(chat, dict):
        return None

    return {
        "message_id": message.get("message_id"),
        "chat_id": str(chat.get("id", "")),
        "chat_type": chat.get("type"),
        "sender_id": (
            str(sender.get("id"))
            if isinstance(sender, dict) and sender.get("id") is not None
            else None
        ),
        "text": message.get("text"),
        "caption": message.get("caption"),
        "date": message.get("date"),
        "media": extract_media(message),
    }


# تحديث أقدم من كده جه من طابور تيليجرام بعد انقطاع: الرد عليه بعد ساعات
# أسوأ من عدم الرد، وبياكل دور الرسائل الجديدة. (١٨ ديسمبر ٢٠٢٦)
STALE_UPDATE_SECONDS = 600


def update_age_seconds(
    update: dict[str, Any], *, now: float | None = None
) -> float | None:
    """كام ثانية عدت من وقت ما الرسالة اتبعتت، لو التحديث فيه رسالة."""
    message = update.get("message") or update.get("channel_post") or {}
    if not isinstance(message, dict):
        return None
    date = message.get("date")
    if not isinstance(date, (int, float)):
        return None
    return max(0.0, float(now if now is not None else time.time()) - float(date))


def is_stale_update(
    update: dict[str, Any], *, now: float | None = None,
    max_age: float = STALE_UPDATE_SECONDS,
) -> bool:
    age = update_age_seconds(update, now=now)
    return age is not None and age > max_age


async def find_telegram_account(
    session: AsyncSession,
    *,
    bot_id: str | None,
) -> dict[str, Any] | None:
    if not bot_id:
        return None

    result = await session.execute(
        text(
            """
            SELECT
                id,
                owner_id,
                provider,
                external_account_id,
                status
            FROM public.kemet_connector_accounts
            WHERE provider = 'telegram'
              AND external_account_id = :bot_id
              AND status = 'active'
            LIMIT 1
            """
        ),
        {"bot_id": bot_id},
    )

    row = result.mappings().first()
    return dict(row) if row else None


async def insert_update_dedupe(
    session: AsyncSession,
    *,
    account: dict[str, Any],
    update_id: str,
    digest: str,
) -> bool:
    """
    Returns True only for the first successfully inserted update.

    source_event_id is scoped to the connector account.
    """
    result = await session.execute(
        text(
            """
            INSERT INTO public.kemet_connector_webhook_events (
                id,
                connector_account_id,
                owner_id,
                provider,
                source_event_id,
                event_digest,
                processing_status,
                received_at
            )
            VALUES (
                gen_random_uuid(),
                :account_id,
                :owner_id,
                'telegram',
                :source_event_id,
                :event_digest,
                'received',
                NOW()
            )
            ON CONFLICT (connector_account_id, source_event_id)
            DO NOTHING
            RETURNING id
            """
        ),
        {
            "account_id": account["id"],
            "owner_id": account["owner_id"],
            "source_event_id": update_id,
            "event_digest": digest,
        },
    )

    return result.scalar_one_or_none() is not None


async def record_inbound_event(
    session: AsyncSession,
    *,
    account: dict[str, Any],
    update_id: str,
    update: dict[str, Any],
) -> None:
    """
    Store an inbound update in the shared delivery event ledger.

    This records an inbound event, not an outbound send attempt.
    outbox_id and provider_message_id are NULL for inbound-only events.
    """
    message = extract_message(update)

    event_type = (
        "inbound_message"
        if message is not None
        else "inbound_update"
    )

    await session.execute(
        text(
            """
            INSERT INTO public.kemet_delivery_events (
                id,
                connector_account_id,
                owner_id,
                provider,
                outbox_id,
                source_event_id,
                event_digest,
                event_type,
                provider_message_id,
                payload,
                occurred_at,
                received_at
            )
            VALUES (
                gen_random_uuid(),
                :account_id,
                :owner_id,
                'telegram',
                NULL,
                :source_event_id,
                :event_digest,
                :event_type,
                NULL,
                CAST(:payload AS jsonb),
                NOW(),
                NOW()
            )
            ON CONFLICT DO NOTHING
            """
        ),
        {
            "account_id": account["id"],
            "owner_id": account["owner_id"],
            "source_event_id": update_id,
            "event_digest": canonical_digest(update),
            "event_type": event_type,
            "payload": json.dumps(
                {
                    "update_id": update.get("update_id"),
                    "message": message,
                    "update_type": (
                        "message"
                        if message is not None
                        else "other"
                    ),
                },
                ensure_ascii=False,
            ),
        },
    )



async def bump_update_high_water(
    session: AsyncSession,
    *,
    account_id: Any,
    update_id: str,
) -> None:
    """Remember the newest update id this account has seen."""
    await session.execute(
        text(
            """
            INSERT INTO public.kemet_connector_cursors (
                connector_account_id, provider, last_update_id, updated_at
            )
            VALUES (:account_id, 'telegram', :update_id, NOW())
            ON CONFLICT (connector_account_id)
            DO UPDATE SET
                last_update_id = GREATEST(
                    public.kemet_connector_cursors.last_update_id,
                    EXCLUDED.last_update_id
                ),
                updated_at = NOW()
            """
        ),
        {"account_id": account_id, "update_id": int(update_id)},
    )


async def update_high_water(
    session: AsyncSession,
    *,
    account_id: Any,
) -> int | None:
    result = await session.execute(
        text(
            """
            SELECT last_update_id
            FROM public.kemet_connector_cursors
            WHERE connector_account_id = :account_id
            """
        ),
        {"account_id": account_id},
    )
    value = result.scalar()
    return int(value) if value is not None else None


async def mark_webhook_processed(
    session: AsyncSession,
    *,
    account_id: Any,
    update_id: str,
) -> None:
    await session.execute(
        text(
            """
            UPDATE public.kemet_connector_webhook_events
            SET
                processing_status = 'processed',
                processed_at = NOW(),
                last_error = NULL
            WHERE connector_account_id = :account_id
              AND source_event_id = :source_event_id
            """
        ),
        {
            "account_id": account_id,
            "source_event_id": update_id,
        },
    )


async def mark_webhook_failed(
    session: AsyncSession,
    *,
    account_id: Any,
    update_id: str,
    error: str,
) -> None:
    await session.execute(
        text(
            """
            UPDATE public.kemet_connector_webhook_events
            SET
                processing_status = 'failed',
                last_error = :error
            WHERE connector_account_id = :account_id
              AND source_event_id = :source_event_id
            """
        ),
        {
            "account_id": account_id,
            "source_event_id": update_id,
            "error": error[:1000],
        },
    )


# A turn that ended without a reply has not finished the event. Marking every
# outcome processed is what turned one transient model failure into silence:
# the retry arrived, saw "processed", and was answered as a duplicate.
SETTLED_TURN_STATUSES = frozenset(
    {
        "answered",
        "app_built",
        "app_build_refused",
        "disabled",
        "drafted",
        "drafted_image",
        "drafted_media",
        "drafted_reminder",
        "drafted_voice",
        "duplicate",
        "no_reply",
        "skipped",
        "unknown_sender",
    }
)

# The draft keys the brain writes for one inbound message. A retry is only a
# duplicate when one of these exists: the inbound row alone is just the record
# that he said something, not that anything answered him.
_REPLY_KEY_PREFIXES = ("brain", "image", "media", "app-build")


async def reply_exists(
    session: AsyncSession,
    *,
    account_id: Any,
    provider_message_id: str,
) -> bool:
    """Whether a reply for this inbound message is already in the outbox."""
    keys = [
        f"{prefix}:telegram:{provider_message_id}"
        for prefix in _REPLY_KEY_PREFIXES
    ]
    result = await session.execute(
        text(
            """
            SELECT 1
            FROM public.kemet_connector_outbox
            WHERE connector_account_id = :a
              AND idempotency_key IN (:k0, :k1, :k2)
              -- A row that is still a draft answered nothing: the approval
              -- failed and the send never happened. Only a row that was
              -- accepted for delivery counts as an answer, so a stuck draft
              -- falls through to the re-draft path instead of being reported
              -- as a duplicate and leaving him in silence.
              AND status IN (
                  'approved', 'queued', 'sending', 'sent', 'uncertain',
                  -- A failed or cancelled send is a finished turn: the
                  -- provider's retry must not re-draft it for ever, one
                  -- model call a round, when a blocked bot will never work.
                  'failed', 'cancelled'
              )
            LIMIT 1
            """
        ),
        {"a": account_id, "k0": keys[0], "k1": keys[1], "k2": keys[2]},
    )
    if result.first() is not None:
        return True

    # A turn the model closed as 'skipped' answered this inbound on purpose
    # and wrote no outbox row, so the outbox alone says nothing was done and
    # the provider's retry re-drafts the same update: one model call a round,
    # and the second answer may not agree with the first. A skipped turn is
    # an answer.
    skipped = await session.execute(
        text(
            """
            SELECT 1
            FROM public.kemet_inbound_messages AS i
            JOIN public.kemet_turns AS t ON t.id = i.turn_id
            WHERE i.connector_account_id = :a
              AND i.provider_message_id = :m
              AND t.status = 'skipped'
            LIMIT 1
            """
        ),
        {"a": account_id, "m": provider_message_id},
    )
    return skipped.first() is not None


logger = logging.getLogger(__name__)

VOICE_LABEL = "[بعت رسالة صوتية]"

# Non-voice media has no text of its own. It is passed on as a label so the
# brain can answer honestly ("مش بشوف الصور") instead of the message being
# dropped or the model pretending it saw the picture.
TELEGRAM_MEDIA_LABELS = {
    "image": "[بعت صورة]",
    "document": "[بعت ملف]",
    "video": "[بعت فيديو]",
    "audio": "[بعت ملف صوتي]",
}


async def handle_telegram_message(
    request: Request,
    *,
    account: dict[str, Any],
    update: dict[str, Any],
) -> str:
    """
    After the update is committed: record a message from a verified chat,
    transcribe it first if it is a voice note, and draft a reply. Best effort; never raises, never blocks the
    webhook. Text messages from a verified private chat are drafted too.
    """
    try:
        message = extract_message(update)
        if not message or message.get("chat_type") != "private":
            return "skipped"
        media = message.get("media") or {}
        is_voice = media.get("kind") == "voice" and bool(media.get("file_id"))
        body_text = (message.get("text") or "").strip()
        if not body_text and media.get("kind"):
            body_text = TELEGRAM_MEDIA_LABELS.get(media["kind"], "")
        if not is_voice and not body_text:
            return "skipped"
        session_factory = getattr(request.app.state, "session_factory", None)
        app_settings = getattr(request.app.state, "settings", None) or settings
        if session_factory is None:
            return "skipped"

        chat_id = message["chat_id"]
        provider_message_id = f"{chat_id}:{message['message_id']}"
        async with session_factory() as session:
            recipient = (
                await session.execute(
                    text(
                        """
                        SELECT id FROM public.kemet_trusted_recipients
                        WHERE connector_account_id = :a
                          AND provider = 'telegram'
                          AND provider_recipient_id = :c
                          AND verified_at IS NOT NULL
                          AND revoked_at IS NULL
                        LIMIT 1
                        """
                    ),
                    {"a": account["id"], "c": chat_id},
                )
            ).mappings().first()
            if recipient is None:
                sender = (update.get("message") or {}).get("from") or {}
                name = " ".join(
                    str(x)
                    for x in (sender.get("first_name"), sender.get("last_name"))
                    if x
                ) or sender.get("username")
                try:
                    from app.pending_contacts import record_pending

                    await record_pending(
                        session,
                        account={**account, "provider": "telegram"},
                        sender_id=chat_id,
                        display_name=name,
                    )
                    await session.commit()
                except Exception:
                    await session.rollback()
                return "unknown_sender"
            inserted = await session.execute(
                text(
                    """
                    INSERT INTO public.kemet_inbound_messages (
                        owner_id, connector_account_id, recipient_id,
                        provider, provider_message_id, message_kind, body,
                        media_mime, media_size, provider_media_id,
                        provider_event_at, created_at
                    ) VALUES (
                        :o, :a, :r, 'telegram', :m, :kind, :body,
                        :mime, :size, :fid, NOW(), NOW()
                    )
                    ON CONFLICT (connector_account_id, provider_message_id)
                    DO NOTHING
                    RETURNING id
                    """
                ),
                {
                    "o": account["owner_id"],
                    "a": account["id"],
                    "r": recipient["id"],
                    "m": provider_message_id,
                    "kind": "voice" if is_voice else "text",
                    "body": None if is_voice else body_text[:4096],
                    "mime": media.get("mime_type") if is_voice else None,
                    "size": media.get("byte_size") if is_voice else None,
                    "fid": media.get("file_id") if is_voice else None,
                },
            )
            fresh = inserted.first() is not None
            stored = None
            if not fresh:
                stored = (
                    await session.execute(
                        text(
                            """
                            SELECT body, message_kind, provider_media_id
                            FROM public.kemet_inbound_messages
                            WHERE connector_account_id = :a
                              AND provider_message_id = :m
                            LIMIT 1
                            """
                        ),
                        {"a": account["id"], "m": provider_message_id},
                    )
                ).mappings().first()
            await session.commit()
        if not fresh:
            if stored is None:
                return "duplicate"
            # The inbound row exists, but the turn that wrote it may never
            # have answered: the row is committed before drafting, so a
            # provider retry lands here with nothing to show for it. A reply
            # in the outbox is what makes this a duplicate; without one the
            # turn still owes him an answer and is drafted again.
            async with session_factory() as session:
                if await reply_exists(
                    session,
                    account_id=account["id"],
                    provider_message_id=provider_message_id,
                ):
                    return "duplicate"
            is_voice = (stored["message_kind"] or "text") == "voice"
            body_text = "" if is_voice else (stored["body"] or "")
            media = (
                {"kind": "voice", "file_id": stored["provider_media_id"]}
                if is_voice
                else {}
            )

        # أوامر الصلاحيات من شات صاحب الحساب: /allow و/always و/deny و/pending.
        # بتنفّذ قبل أي رد عادي، والرد عليها بيروح شات صاحب الحساب نفسه
        # اللي مستثنى من بوابة الصلاحيات. (١٩ ديسمبر ٢٠٢٦)
        if fresh and body_text.startswith("/"):
            own_chat = str(
                getattr(app_settings, "auto_reply_chat_id", "") or ""
            ).strip()
            if own_chat and str(chat_id) == own_chat:
                from app import permission_commands
                from app.outbox_repository import OutboxRepository

                async with session_factory() as cmd_session:
                    answer = await permission_commands.handle(
                        cmd_session,
                        owner_id=str(account["owner_id"]),
                        body=body_text,
                    )
                if answer:
                    try:
                        async with session_factory() as reply_session:
                            repository = OutboxRepository(reply_session)
                            draft = await repository.create_draft(
                                owner_id=account["owner_id"],
                                connector_account_id=account["id"],
                                recipient_id=recipient["id"],
                                provider="telegram",
                                message_kind="text",
                                payload={"text": answer},
                                idempotency_key=f"perm-cmd:{provider_message_id}",
                            )
                            outbox_id = (
                                draft["id"]
                                if isinstance(draft, dict)
                                else draft.id
                            )
                            digest = (
                                draft["payload_digest"]
                                if isinstance(draft, dict)
                                else draft.payload_digest
                            )
                            await repository.approve(
                                owner_id=account["owner_id"],
                                outbox_id=outbox_id,
                                expected_payload_digest=digest,
                            )
                            await reply_session.commit()
                    except Exception:
                        logger.exception("permission command reply failed")
                    return "permission_command"

        # A reaction first: it lands while the reply is still being written,
        # so he sees KEMET noticed before the answer arrives. Best effort -
        # a refused or failed reaction never touches the reply. Only on the
        # first pass: a retry is the same message and it was already marked.
        if fresh:
            try:
                from app.adapters.telegram import TelegramAdapter
                from app.provider_credentials import ComposedSecretResolver
                from app.reactions import choose_reaction

                emoji = choose_reaction(
                    body_text or VOICE_LABEL, seed=message["message_id"]
                )
                credential = await ComposedSecretResolver(
                    session_factory, app_settings
                ).resolve(f"db://telegram/{account['owner_id']}")
                await TelegramAdapter(credential=credential).set_reaction(
                    recipient_id=chat_id,
                    message_id=message["message_id"],
                    emoji=emoji,
                )
            except Exception as exc:
                logger.info(
                    "telegram reaction skipped: %s", type(exc).__name__
                )

        voice = (update.get("message") or {}).get("voice") or {}
        item = {
            "account": account,
            "recipient_id": recipient["id"],
            "provider_message_id": provider_message_id,
            "inbound_text": VOICE_LABEL if is_voice else body_text,
            "provider": "telegram",
            "message_kind": "voice" if is_voice else "text",
            "media_ref": media.get("file_id") if is_voice else None,
            "duration_seconds": voice.get("duration"),
        }
        if is_voice:
            await transcribe_inbound_item(
                session_factory, settings=app_settings, item=item
            )

        # طلب أداة واضح بيتنفّذ من محرك الأدوات الحقيقي بدل ما الموديل يخمّن، زي مسار واتساب — ومش على نص جاي من تحويل صوت (١٩ ديسمبر ٢٠٢٦)
        if not is_voice:
            from app import tool_intent

            tool_reply = None
            try:
                tool_reply = await tool_intent.handle(str(item.get("inbound_text") or ""))
            except Exception as exc:
                logger.warning("tool intent skipped: %s", redact.scrub(exc))

            if tool_reply:
                from app.brain.drafting import BrainService

                async with session_factory() as session:
                    service = BrainService(session, settings=app_settings)
                    draft = await service._create_draft(
                        owner_id=account["owner_id"],
                        connector_account_id=account["id"],
                        recipient_id=recipient["id"],
                        provider="telegram",
                        text_body=tool_reply,
                        idempotency_key=f"tool:telegram:{recipient['id']}:{provider_message_id}",
                    )
                    if draft.get("status") != "failed":
                        await service._auto_approve_own_chat(draft, recipient_id=recipient["id"])
                    return "drafted"

        from app.brain.drafting import BrainService

        async with session_factory() as session:
            result = await BrainService(
                session, settings=app_settings
            ).draft_for_inbound(
                account=account,
                recipient_id=recipient["id"],
                inbound_text=item["inbound_text"],
                provider_message_id=provider_message_id,
                provider="telegram",
                reply_as_voice=is_voice,
            )
        return str(result.get("status", "failed"))
    except Exception as exc:
        # نوع الخطأ لوحده بيخفي السبب: AttributeError في أي سطر جوه البلوك
        # بيسيب نفس السطر الغامض في اللوج. الرسالة والتريس هما اللي بيوصّلوا
        # للسطر الغلط. (١٩ ديسمبر ٢٠٢٦ — طلب الوالد.)
        logger.warning("telegram handling failed: %s", exc, exc_info=True)
        return "failed"


def require_telegram_secret(
    secret_header: str | None = Header(
        default=None,
        alias="X-Telegram-Bot-Api-Secret-Token",
    ),
) -> None:
    """The gate that runs before the session dependency is created.

    FastAPI resolves dependencies in signature order, so declaring this one
    first means an unauthenticated request is rejected before any database
    session is opened. Without it the endpoint would authenticate only after
    the session already existed.
    """
    if settings.telegram_webhook_secret:
        verify_telegram_secret(
            supplied_secret=secret_header,
            expected_secret=settings.telegram_webhook_secret,
        )


@router.post("")
async def telegram_webhook(
    request: Request,
    _gate: None = Depends(require_telegram_secret),
    secret_header: str | None = Header(
        default=None,
        alias="X-Telegram-Bot-Api-Secret-Token",
    ),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    # The wait from this request arriving to the turn existing is a stage.
    timing.mark_arrival()

    # The signature is checked before anything else, and before any database
    # work: an unauthenticated caller must not be able to make this endpoint
    # open a session or read a row. When the secret is configured in the
    # environment it is the only source consulted, so the common path never
    # touches the database at all.
    if settings.telegram_webhook_secret:
        verify_telegram_secret(
            supplied_secret=secret_header,
            expected_secret=settings.telegram_webhook_secret,
        )
        expected_secrets = [settings.telegram_webhook_secret]
    else:
        from app.provider_credentials import ProviderCredentials

        try:
            expected_secrets = await ProviderCredentials(
                session, app_settings=settings
            ).candidates("telegram", "webhook_secret")
        except Exception:
            await session.rollback()
            expected_secrets = []
    if not expected_secrets:
        verify_telegram_secret(
            supplied_secret=secret_header, expected_secret=None
        )
    verified = False
    for candidate in expected_secrets:
        try:
            verify_telegram_secret(
                supplied_secret=secret_header, expected_secret=candidate
            )
            verified = True
            break
        except HTTPException:
            continue
    if not verified:
        verify_telegram_secret(
            supplied_secret=None, expected_secret=expected_secrets[0]
        )

    # Reject an oversized body before it is loaded into memory: reading the
    # whole body first means the size limit only fires after the allocation.
    declared_length = request.headers.get("content-length")
    if declared_length is not None:
        try:
            declared_bytes = int(declared_length)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Invalid Content-Length header.",
            )
        if declared_bytes > settings.max_request_bytes:
            raise HTTPException(
                status_code=413,
                detail="Telegram update is too large.",
            )

    raw_body = await request.body()

    # Second gate for a chunked body with no declared length.
    if len(raw_body) > settings.max_request_bytes:
        raise HTTPException(
            status_code=413,
            detail="Telegram update is too large.",
        )

    try:
        update = json.loads(raw_body)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON update.",
        ) from exc

    if not isinstance(update, dict):
        raise HTTPException(
            status_code=400,
            detail="Telegram update must be a JSON object.",
        )

    update_id = update.get("update_id")

    if not isinstance(update_id, (int, str)):
        raise HTTPException(
            status_code=400,
            detail="Telegram update_id is required.",
        )

    update_id_text = str(update_id)

    if not update_id_text.isdigit():
        raise HTTPException(
            status_code=400,
            detail="Invalid Telegram update_id.",
        )

    # ٢٠٠ للتحديث القديم: بنقوله «وصل» من غير ما نجاوب عليه، عشان تيليجرام
    # مايعيدهوش تاني، وماياكلش دور الرسائل الجديدة. (١٨ ديسمبر ٢٠٢٦)
    if is_stale_update(update):
        logger.info(
            "telegram update dropped as stale: %.0fs old",
            update_age_seconds(update) or 0,
        )
        return {"ok": True, "dropped": "stale"}

    # The Telegram Bot API update does not reliably identify the bot
    # account in every update. The webhook URL must therefore be bound
    # to a single active Telegram connector account.
    configured_account_id = getattr(
        settings,
        "telegram_connector_account_id",
        None,
    )

    account = None

    if configured_account_id:
        result = await session.execute(
            text(
                """
                SELECT
                    id,
                    owner_id,
                    provider,
                    external_account_id,
                    status
                FROM public.kemet_connector_accounts
                WHERE id = :account_id
                  AND provider = 'telegram'
                  AND status = 'active'
                LIMIT 1
                """
            ),
            {"account_id": configured_account_id},
        )
        row = result.mappings().first()
        account = dict(row) if row else None

    if account is None and not configured_account_id:
        # No account id in the environment: use the one saved from the
        # settings screen (the newest active Telegram account).
        result = await session.execute(
            text(
                """
                SELECT id, owner_id, provider, external_account_id, status
                FROM public.kemet_connector_accounts
                WHERE provider = 'telegram' AND status = 'active'
                ORDER BY created_at DESC
                LIMIT 1
                """
            )
        )
        row = result.mappings().first()
        account = dict(row) if row else None

    if account is None:
        raise HTTPException(
            status_code=503,
            detail=(
                "No active Telegram connector account is bound "
                "to this webhook."
            ),
        )

    digest = hashlib.sha256(raw_body).hexdigest()

    try:
        inserted = await insert_update_dedupe(
            session,
            account=account,
            update_id=update_id_text,
            digest=digest,
        )

        if not inserted:
            # A retry of an event that never finished is not a duplicate: it
            # is the same update arriving again because the reply never
            # happened. Only an event that actually got its reply is skipped.
            previous = (
                await session.execute(
                    text(
                        """
                        SELECT processing_status
                        FROM public.kemet_connector_webhook_events
                        WHERE connector_account_id = :account_id
                          AND source_event_id = :source_event_id
                        """
                    ),
                    {
                        "account_id": account["id"],
                        "source_event_id": update_id_text,
                    },
                )
            ).scalar()

            if previous not in ("received", "failed"):
                await session.commit()
                return {
                    "ok": True,
                    "duplicate": True,
                }

            # An event that never finished can be tried again, but only while
            # it is still the newest thing that arrived. A retry of an old
            # event, after newer updates have been processed, would answer a
            # question the conversation has already moved past.
            high_water = await update_high_water(
                session, account_id=account["id"]
            )
            if high_water is not None and int(update_id_text) < high_water:
                await mark_webhook_failed(
                    session,
                    account_id=account["id"],
                    update_id=update_id_text,
                    error="Superseded by a newer update; not retried.",
                )
                await session.commit()
                return {
                    "ok": True,
                    "duplicate": True,
                    "superseded": True,
                }

        await record_inbound_event(
            session,
            account=account,
            update_id=update_id_text,
            update=update,
        )

        await bump_update_high_water(
            session,
            account_id=account["id"],
            update_id=update_id_text,
        )

        # The event is committed as received. It is marked processed only
        # once the reply exists, so a reply that dies stays retryable instead
        # of leaving an event that looks finished and never answered anyone.
        await session.commit()

    except Exception:
        await session.rollback()
        raise

    try:
        voice_status = await handle_telegram_message(
            request, account=account, update=update
        )
    except Exception as exc:
        # Record why it failed, but never let the record-keeping hide the
        # original error: the caller still gets the failure.
        try:
            await session.rollback()
            await mark_webhook_failed(
                session,
                account_id=account["id"],
                update_id=update_id_text,
                error=f"{type(exc).__name__}: {exc}",
            )
            await session.commit()
        except Exception:
            logger.warning("could not record the failed webhook event")
        raise
    else:
        # Only a turn that ended with something to show finishes the event.
        # "failed" is the brain's own answer when a model or a search call
        # died, and it has to stay retryable.
        if voice_status in SETTLED_TURN_STATUSES:
            await mark_webhook_processed(
                session,
                account_id=account["id"],
                update_id=update_id_text,
            )
        else:
            await mark_webhook_failed(
                session,
                account_id=account["id"],
                update_id=update_id_text,
                error=f"turn ended with {voice_status}",
            )
        await session.commit()

    if voice_status not in SETTLED_TURN_STATUSES:
        # 200 tells the provider the update is delivered, so it never comes
        # back: a transient failure would end as silence. 503 is the signal
        # that makes it retry, and the retry path now drafts.
        raise HTTPException(
            status_code=503,
            detail="The reply was not drafted; the update stays retryable.",
        )

    response_body = {
        "ok": True,
        "duplicate": False,
        "recorded": True,
    }
    if voice_status != "skipped":
        response_body["drafting"] = voice_status
    return response_body