"""
One conversation per person across the app, WhatsApp and Telegram.

Nothing here runs unless the owner switches the feature on with
KEMET_UNIFIED_CHANNELS=true. With it off every recipient row stays its own
conversation and the app behaves exactly as before.

The moving parts:

* A person id on every trusted recipient. NULL means "this row is its own
  person", so a stranger who writes to the bot keeps an isolated thread. The
  owner's own Telegram chat and WhatsApp number are pointed at one person
  (the owner id) by :func:`ensure_owner_channels`.
* A turn: one question, whichever surface it arrived on. The same text from
  the same person inside one dedupe window is the same turn, so asking on
  WhatsApp and Telegram at once is answered once.
* Fan-out: the single answer is drafted for every channel of that person.
"""

from __future__ import annotations

import logging
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# Two surfaces carrying the same question land seconds apart; three minutes
# covers a slow phone without merging two separate asks.
DEDUPE_WINDOW_MINUTES = 3

_WHITESPACE = re.compile(r"\s+")
# Letters and digits of any script; punctuation, emoji and spacing dropped.
_NON_WORD = re.compile(r"[\W_]+", re.UNICODE)
_DIGITS = re.compile(r"\D+")


def enabled(settings: Any) -> bool:
    """True only when the unified-channel feature is switched on."""
    return bool(getattr(settings, "unified_channels", False))


def digits(value: Any) -> str:
    return _DIGITS.sub("", str(value or ""))


def channel_key(provider: str, external: Any) -> tuple[str, str]:
    """
    One key per reachable channel.

    WhatsApp numbers match on their digits, so a row stored with a plus and a
    row stored without it are the same channel. Every other provider keeps its
    id exact, because a Telegram chat id can be negative.
    """
    if provider == "whatsapp":
        return (provider, digits(external))
    return (provider, str(external))


def text_key(value: str | None) -> str:
    """
    Normalise a message so the same question sent on two surfaces matches.

    Case, spacing, punctuation and emoji are dropped; the words and digits
    are kept, Arabic included.
    """
    raw = _WHITESPACE.sub(" ", (value or "").strip().lower())
    if not raw:
        return ""
    return _NON_WORD.sub("", raw)[:512]


def bucket_for(moment: datetime | None = None) -> datetime:
    """Floor a moment to the start of its dedupe window (UTC)."""
    now = moment or datetime.now(timezone.utc)
    size = DEDUPE_WINDOW_MINUTES * 60
    floored = int(now.timestamp()) // size * size
    return datetime.fromtimestamp(floored, tz=timezone.utc)


async def person_for_recipient(
    session: AsyncSession,
    *,
    owner_id: UUID,
    recipient_id: Any,
) -> UUID | None:
    """The person a recipient row belongs to, or None if the row is gone."""
    row = (
        await session.execute(
            text(
                """
                SELECT COALESCE(person_id, id) AS person_id
                FROM public.kemet_trusted_recipients
                WHERE id = :recipient_id
                  AND owner_id = :owner_id
                  AND revoked_at IS NULL
                """
            ),
            {"recipient_id": recipient_id, "owner_id": owner_id},
        )
    ).first()
    if row is None:
        return None
    return UUID(str(row[0]))


async def channels_for_person(
    session: AsyncSession,
    *,
    owner_id: UUID,
    person_id: UUID,
) -> list[dict[str, Any]]:
    """Every verified, live channel the person can be reached on."""
    rows = (
        await session.execute(
            text(
                """
                SELECT id, provider, connector_account_id,
                       provider_recipient_id, display_name,
                       service_window_expires_at
                FROM public.kemet_trusted_recipients
                WHERE owner_id = :owner_id
                  AND COALESCE(person_id, id) = :person_id
                  AND verified_at IS NOT NULL
                  AND revoked_at IS NULL
                ORDER BY
                    CASE provider WHEN 'telegram' THEN 0 ELSE 1 END,
                    created_at
                """
            ),
            {"owner_id": owner_id, "person_id": person_id},
        )
    ).mappings().all()

    # One answer per channel, even if the table holds two rows for one number:
    # a duplicate row would send the same reply twice. WhatsApp numbers match on
    # their digits, Telegram ids stay exact because a chat id can be negative.
    seen: set[tuple[str, str]] = set()
    channels: list[dict[str, Any]] = []

    for row in rows:
        key = channel_key(row["provider"], row["provider_recipient_id"])
        if key in seen:
            continue
        seen.add(key)
        channels.append(dict(row))

    return channels


async def ensure_telegram_connector(session: AsyncSession, *, settings: Any) -> str | None:
    """Create the connector account the Telegram webhook binds to.

    ١٨ ديسمبر ٢٠٢٦: البوت كان مستلم التحديثات وبيرد ٥٠٣ فورًا، لأن مفيش
    حساب تيليجرام نشط يتربط بيه الويب هوك. الإعدادات كانت محفوظة والبوت
    شغال، بس صف الحساب كان ناقص. الحل العام: لو فيه توكن محفوظ وشات آي دي
    متظبّط، نتأكد إن الحساب موجود ونشط — مش حالة خاصة لشات واحد.
    """
    chat_id = str(getattr(settings, "auto_reply_chat_id", "") or "").strip()
    if not chat_id:
        return None
    row = (await session.execute(
        text(
            "SELECT id FROM public.kemet_connector_accounts "
            "WHERE provider = 'telegram' AND status = 'active' LIMIT 1"
        )
    )).first()
    if row is not None:
        return str(row[0])

    owner = (await session.execute(
        text(
            "SELECT owner_id FROM public.kemet_trusted_recipients "
            "WHERE provider = 'telegram' AND provider_recipient_id = :c LIMIT 1"
        ),
        {"c": chat_id},
    )).first()
    if owner is None:
        # مفيش صف مستلم للشات ده: البوت بتاع صاحب التطبيق، وأول حساب هو هو.
        owner = (await session.execute(
            text("SELECT id FROM public.kemet_users "
                 "ORDER BY created_at ASC LIMIT 1")
        )).first()
    if owner is None:
        return None

    from app.provider_credentials import ProviderCredentials

    credentials = ProviderCredentials(session, app_settings=settings)
    # التوكن ممكن يكون في البيئة (env://KEMET_SECRET_TELEGRAM_PRIMARY) مش
    # في القاعدة، وده الحال على النسخة الشغالة. (١٨ ديسمبر ٢٠٢٦)
    env_ref = ""
    if str(os.environ.get("KEMET_SECRET_TELEGRAM_PRIMARY", "") or "").strip():
        env_ref = "env://KEMET_SECRET_TELEGRAM_PRIMARY"
    tokens = await credentials.candidates("telegram", "bot_token")
    if env_ref:
        existing = (await session.execute(
            text(
                "SELECT id FROM public.kemet_connector_accounts "
                "WHERE provider = 'telegram' AND credential_ref = :r LIMIT 1"
            ),
            {"r": env_ref},
        )).first()
        if existing is not None:
            await session.execute(
                text(
                    "UPDATE public.kemet_connector_accounts "
                    "SET status = 'active', external_account_id = :e, updated_at = NOW() "
                    "WHERE id = :i"
                ),
                {"e": chat_id, "i": existing[0]},
            )
            logger.info(
                "unified: telegram connector account reactivated for the configured chat"
            )
            return str(existing[0])
        from app.connector_accounts import ConnectorAccountsRepository

        account = await ConnectorAccountsRepository(session).create(
            owner_id=owner[0],
            provider="telegram",
            external_account_id=chat_id,
            display_name="Telegram",
            credential_ref=env_ref,
        )
        logger.info(
            "unified: telegram connector account created for the configured chat"
        )
        return str(account["id"] if isinstance(account, dict) else account)
    if not any(str(token or "").strip() for token in tokens):
        return None
    account_id = await credentials.ensure_account(
        owner[0], "telegram",
        external_account_id=chat_id,
        display_name="Telegram",
    )
    logger.info(
        "unified: telegram connector account created from saved credentials"
    )
    return str(account_id)


async def ensure_owner_channels(
    session: AsyncSession,
    *,
    settings: Any,
    owner_id: UUID,
) -> UUID | None:
    """
    Point the owner's own Telegram chat and WhatsApp number at one person.

    The two channels are identified by the same settings that already
    auto-approve replies to him (KEMET_AUTO_REPLY_CHAT_ID and
    KEMET_AUTO_REPLY_WHATSAPP_NUMBER), so no new configuration is needed and
    no other recipient is touched. A missing row for his own channel is
    created as a verified recipient, because a channel he has configured is
    by definition reachable by him.

    A channel he revoked is left revoked: startup links his channels, it does
    not overrule him. And a WhatsApp number matches the row the webhook made
    whatever punctuation the configured number carries, because a second row
    for one number would send every answer twice.

    Returns the person id when at least one of his channels is linked. The
    caller commits.
    """
    chat_id = str(getattr(settings, "auto_reply_chat_id", "") or "").strip()
    wa_number = digits(getattr(settings, "auto_reply_whatsapp_number", ""))

    wanted = [("telegram", chat_id), ("whatsapp", wa_number)]
    linked = 0

    for provider, external in wanted:
        if not external:
            continue

        account = (
            await session.execute(
                text(
                    """
                    SELECT id, owner_id
                    FROM public.kemet_connector_accounts
                    WHERE owner_id = :owner_id
                      AND provider = :provider
                      AND status = 'active'
                    ORDER BY created_at DESC
                    LIMIT 1
                    """
                ),
                {"owner_id": owner_id, "provider": provider},
            )
        ).mappings().first()
        # يُنفَّذ مرة لكل مالك عند الإقلاع: بمستوى info سيظهر 2778 مالكا × 2 مزوّدين
        # مدموجين بين أسطر سجل النشر الحقيقية.
        if account is None:
            logger.debug(
                "unified: no active %s account for owner; channel not linked",
                provider,
            )
            continue

        # Match the row the webhook created rather than the exact string in
        # configuration: a WhatsApp number arrives with and without the plus,
        # and a second row for one number would send every answer twice.
        external_key = digits(external) if provider == "whatsapp" else external

        existing = (
            await session.execute(
                text(
                    """
                    SELECT id, revoked_at
                    FROM public.kemet_trusted_recipients
                    WHERE owner_id = :owner_id
                      AND connector_account_id = :account_id
                      AND provider = :provider
                      AND (
                          CASE
                              WHEN :provider = 'whatsapp'
                              THEN regexp_replace(
                                  provider_recipient_id, '\\D', '', 'g'
                              )
                              ELSE provider_recipient_id
                          END
                      ) = :external
                    ORDER BY (revoked_at IS NULL) DESC, created_at
                    LIMIT 1
                    """
                ),
                {
                    "owner_id": account["owner_id"],
                    "account_id": account["id"],
                    "provider": provider,
                    "external": external_key,
                },
            )
        ).mappings().first()

        if existing is not None and existing["revoked_at"] is not None:
            logger.info(
                "unified: owner revoked the %s channel; not re-linking it",
                provider,
            )
            continue

        if existing is None:
            inserted = (
                await session.execute(
                    text(
                        """
                        INSERT INTO public.kemet_trusted_recipients (
                            owner_id,
                            connector_account_id,
                            provider,
                            provider_recipient_id,
                            display_name,
                            verified_at,
                            person_id
                        )
                        VALUES (
                            :owner_id,
                            :account_id,
                            :provider,
                            :external,
                            NULL,
                            now(),
                            :person_id
                        )
                        ON CONFLICT (connector_account_id, provider_recipient_id)
                        DO NOTHING
                        RETURNING id
                        """
                    ),
                    {
                        "owner_id": account["owner_id"],
                        "account_id": account["id"],
                        "provider": provider,
                        "external": external_key,
                        "person_id": account["owner_id"],
                    },
                )
            ).first()
            if inserted is None:
                logger.info(
                    "unified: %s channel row exists but could not be linked",
                    provider,
                )
                continue
        else:
            await session.execute(
                text(
                    """
                    UPDATE public.kemet_trusted_recipients
                    SET person_id = :person_id,
                        verified_at = COALESCE(verified_at, now()),
                        updated_at = now()
                    WHERE id = :recipient_id
                    """
                ),
                {"person_id": account["owner_id"], "recipient_id": existing["id"]},
            )

        linked += 1

    if not linked:
        return None
    return UUID(str(owner_id))


async def open_or_new_turn(
    session: AsyncSession,
    *,
    owner_id: UUID,
    person_id: UUID,
    text_body: str,
    provider: str,
    bucket: datetime | None = None,
) -> dict[str, Any]:
    """
    The turn for this question, creating it when it is new.

    ``duplicate`` is True when the same person already asked the same text
    inside this window, on this or another surface: the caller answers the
    existing turn instead of producing a second answer. The caller commits.
    """
    key = text_key(text_body)
    window = bucket or bucket_for()

    # النافذة ٣ دقايق، والصفوف متخزنة في باكتات عشان الفهرس الفريد. سؤال
    # اتسأل ١٢:٠٢:٥٩ واتسأل تاني ١٢:٠٣:٠١ بيقع في باكتين، والشخص بياخد
    # ردّين على سؤال واحد. القراءة هنا بتبص على الباكت اللي قبله كمان،
    # فالنافذة تبقى نافذة فعلية مش حواف باكتات.
    earlier = (
        await session.execute(
            text(
                """
                SELECT id, status, reply_text
                FROM public.kemet_turns
                WHERE owner_id = :owner_id
                  AND person_id = :person_id
                  AND text_key = :text_key
                  AND dedupe_bucket >= :floor
                  AND dedupe_bucket <= :bucket
                ORDER BY dedupe_bucket DESC
                LIMIT 1
                """
            ),
            {
                "owner_id": owner_id,
                "person_id": person_id,
                "text_key": key,
                "floor": window - timedelta(minutes=DEDUPE_WINDOW_MINUTES),
                "bucket": window,
            },
        )
    ).mappings().first()

    if earlier is not None:
        return {
            "id": str(earlier["id"]),
            "duplicate": True,
            "status": str(earlier["status"]),
            "reply_text": earlier["reply_text"],
        }

    inserted = (
        await session.execute(
            text(
                """
                INSERT INTO public.kemet_turns (
                    owner_id,
                    person_id,
                    text,
                    text_key,
                    first_provider,
                    dedupe_bucket
                )
                VALUES (
                    :owner_id,
                    :person_id,
                    :text,
                    :text_key,
                    :provider,
                    :bucket
                )
                ON CONFLICT (owner_id, person_id, text_key, dedupe_bucket)
                DO NOTHING
                RETURNING id, status
                """
            ),
            {
                "owner_id": owner_id,
                "person_id": person_id,
                "text": text_body[:4096],
                "text_key": key,
                "provider": provider,
                "bucket": window,
            },
        )
    ).first()

    if inserted is not None:
        return {
            "id": str(inserted[0]),
            "duplicate": False,
            "status": str(inserted[1]),
        }

    existing = (
        await session.execute(
            text(
                """
                SELECT id, status, reply_text
                FROM public.kemet_turns
                WHERE owner_id = :owner_id
                  AND person_id = :person_id
                  AND text_key = :text_key
                  AND dedupe_bucket = :bucket
                LIMIT 1
                """
            ),
            {
                "owner_id": owner_id,
                "person_id": person_id,
                "text_key": key,
                "bucket": window,
            },
        )
    ).mappings().first()

    if existing is None:
        # The insert lost a race to a row that has since gone; treat it as
        # a fresh turn rather than dropping the message.
        return {"id": None, "duplicate": False, "status": "open"}

    return {
        "id": str(existing["id"]),
        "duplicate": True,
        "status": str(existing["status"]),
        "reply_text": existing["reply_text"],
    }


async def finish_turn(
    session: AsyncSession,
    *,
    turn_id: Any,
    status: str,
    reply_text: str | None = None,
    delivery_note: Any = None,
) -> None:
    """Record what the turn ended as. The caller commits."""
    if not turn_id:
        return
    import json as _json

    await session.execute(
        text(
            """
            UPDATE public.kemet_turns
            SET status = :status,
                reply_text = COALESCE(:reply_text, reply_text),
                delivery_note = COALESCE(CAST(:note AS jsonb), delivery_note),
                answered_at = CASE
                    WHEN :status = 'answered' THEN now()
                    ELSE answered_at
                END,
                updated_at = now()
            WHERE id = :turn_id
            """
        ),
        {
            "status": status,
            "reply_text": (reply_text or None),
            "note": _json.dumps(delivery_note, ensure_ascii=False)
            if delivery_note is not None
            else None,
            "turn_id": turn_id,
        },
    )


async def attach_inbound_turn(
    session: AsyncSession,
    *,
    connector_account_id: Any,
    provider_message_id: str,
    turn_id: Any,
) -> None:
    """Point the stored inbound message at the turn it opened. Caller commits."""
    if not turn_id:
        return
    await session.execute(
        text(
            """
            UPDATE public.kemet_inbound_messages
            SET turn_id = :turn_id
            WHERE connector_account_id = :account_id
              AND provider_message_id = :provider_message_id
              AND turn_id IS NULL
            """
        ),
        {
            "turn_id": turn_id,
            "account_id": connector_account_id,
            "provider_message_id": provider_message_id,
        },
    )


def whatsapp_window_open(channel: dict[str, Any], *, now: datetime | None = None) -> bool:
    """
    Meta only allows a free-form message inside the 24-hour service window
    that the person's own message opens. Outside it a template is required,
    and sending a template as a chat reply would be worse than not sending.
    """
    window = channel.get("service_window_expires_at")
    if window is None:
        return False
    if isinstance(window, str):
        try:
            window = datetime.fromisoformat(window.replace("Z", "+00:00"))
        except ValueError:
            return False
    if window.tzinfo is None:
        window = window.replace(tzinfo=timezone.utc)
    return window > (now or datetime.now(timezone.utc))


def window_note(channel: dict[str, Any]) -> str:
    return (
        "whatsapp service window closed: Meta refuses a free-form message "
        "more than 24 hours after the person's last message on that number"
    )


def dedupe_window() -> timedelta:
    return timedelta(minutes=DEDUPE_WINDOW_MINUTES)


# ---------------------------------------------------------------------------
# The app as a third surface
# ---------------------------------------------------------------------------

APP_PROVIDER = "app"

# How each surface ended, in the order the delivery line reads.
_SURFACE_ORDER = ("app", "telegram", "whatsapp")


def app_surface_enabled(settings: Any, owner_id: Any) -> bool:
    """True only for an owner listed in KEMET_UNIFIED_APP_OWNERS.

    The unified turn itself is on by default; the app as a third surface is
    new, so it opens one account at a time. Empty means nobody, "*" means
    every owner.
    """
    raw = str(getattr(settings, "unified_app_owners", "") or "").strip()
    if not raw:
        return False
    if raw == "*":
        return True
    allowed = {item.strip().lower() for item in raw.split(",") if item.strip()}
    return str(owner_id).lower() in allowed


def app_surface() -> dict[str, Any]:
    """The app itself: no connector account and no provider recipient id."""
    return {
        "id": None,
        "provider": APP_PROVIDER,
        "connector_account_id": None,
        "provider_recipient_id": None,
        "display_name": "التطبيق",
        "service_window_expires_at": None,
    }


async def surfaces_for_person(
    session: AsyncSession,
    *,
    owner_id: UUID,
    person_id: UUID,
) -> list[dict[str, Any]]:
    """Every surface of one person: the app first, then their live channels."""
    channels = await channels_for_person(
        session, owner_id=owner_id, person_id=person_id
    )
    return [app_surface()] + channels


async def conversation_for_person(
    session: AsyncSession,
    *,
    owner_id: UUID,
    person_id: UUID,
) -> Any:
    """The app conversation that holds this person's thread.

    The conversation tagged with the person wins. Otherwise the oldest
    conversation of the owner is tagged, so an existing thread keeps its
    messages instead of a second empty thread appearing beside it.
    """
    tagged = (
        await session.execute(
            text(
                """
                SELECT id
                FROM kemet_app_conversations
                WHERE owner_id = :owner_id AND person_id = :person_id
                ORDER BY created_at
                LIMIT 1
                """
            ),
            {"owner_id": owner_id, "person_id": person_id},
        )
    ).scalar()

    if tagged is not None:
        return tagged

    oldest = (
        await session.execute(
            text(
                """
                SELECT id
                FROM kemet_app_conversations
                WHERE owner_id = :owner_id
                ORDER BY created_at
                LIMIT 1
                """
            ),
            {"owner_id": owner_id},
        )
    ).scalar()

    if oldest is not None:
        await session.execute(
            text(
                """
                UPDATE kemet_app_conversations
                SET person_id = :person_id, updated_at = now()
                WHERE id = :id
                """
            ),
            {"person_id": person_id, "id": oldest},
        )
        return oldest

    created = (
        await session.execute(
            text(
                """
                INSERT INTO kemet_app_conversations (owner_id, person_id, title)
                VALUES (:owner_id, :person_id, '')
                RETURNING id
                """
            ),
            {"owner_id": owner_id, "person_id": person_id},
        )
    ).scalar()
    return created


async def write_app_reply(
    session: AsyncSession,
    *,
    owner_id: UUID,
    person_id: UUID,
    turn_id: Any,
    body: str,
    status: str = "draft",
    delivery_note: Any = None,
) -> dict[str, Any]:
    """Write the one answer into the app thread. Safe to call twice.

    The unique index on (conversation_id, turn_id) for outbound rows is what
    makes a retried fan-out read the row it already wrote instead of writing
    the reply twice.
    """
    conversation_id = await conversation_for_person(
        session, owner_id=owner_id, person_id=person_id
    )

    existing = None
    if turn_id is not None:
        existing = (
            await session.execute(
                text(
                    """
                    SELECT id, status
                    FROM kemet_app_messages
                    WHERE conversation_id = :conversation_id
                      AND turn_id = :turn_id
                      AND direction = 'outbound'
                    """
                ),
                {"conversation_id": conversation_id, "turn_id": turn_id},
            )
        ).mappings().first()

    if existing is not None:
        return {
            "status": "already_written",
            "conversation_id": str(conversation_id),
            "message_id": str(existing["id"]),
            "message_status": existing["status"],
        }

    import json as _json

    message_id = (
        await session.execute(
            text(
                """
                INSERT INTO kemet_app_messages (
                    conversation_id, owner_id, direction, body, status,
                    turn_id, delivery_note
                )
                VALUES (
                    :conversation_id, :owner_id, 'outbound', :body, :status,
                    :turn_id, CAST(:note AS jsonb)
                )
                RETURNING id
                """
            ),
            {
                "conversation_id": conversation_id,
                "owner_id": owner_id,
                "body": body,
                "status": status,
                "turn_id": turn_id,
                "note": _json.dumps(delivery_note, ensure_ascii=False)
                if delivery_note is not None
                else None,
            },
        )
    ).scalar()

    await session.execute(
        text(
            "UPDATE kemet_app_conversations SET updated_at = now() WHERE id = :id"
        ),
        {"id": conversation_id},
    )

    return {
        "status": "written",
        "conversation_id": str(conversation_id),
        "message_id": str(message_id),
        "message_status": status,
    }


async def record_delivery_note(
    session: AsyncSession,
    *,
    owner_id: UUID,
    message_id: Any,
    note: Any,
) -> None:
    """Store how each surface received this reply. Caller commits."""
    if not message_id or note is None:
        return

    import json as _json

    await session.execute(
        text(
            """
            UPDATE kemet_app_messages
            SET delivery_note = CAST(:note AS jsonb)
            WHERE id = :message_id AND owner_id = :owner_id
            """
        ),
        {
            "note": _json.dumps(note, ensure_ascii=False),
            "message_id": message_id,
            "owner_id": owner_id,
        },
    )


def delivery_line(note: Any) -> str:
    """The line under a reply: which surfaces got it, and which is waiting."""
    if not isinstance(note, dict):
        return ""

    parts: list[str] = []
    for provider in _SURFACE_ORDER:
        state = note.get(provider)
        if state in (None, "", "skipped"):
            continue
        if provider == APP_PROVIDER:
            if state in ("written", "drafted", "approved"):
                parts.append("التطبيق")
            continue
        if provider == "telegram":
            if state in ("sent", "drafted", "approved"):
                parts.append("تيليجرام")
            continue
        if provider == "whatsapp":
            if state in ("sent", "drafted", "approved"):
                parts.append("واتساب")
            elif state == "window_closed":
                parts.append("واتساب (مستني رسالة منك)")

    if not parts:
        return ""
    return "اتسلّم على: " + " · ".join(parts)


def note_from_delivery(delivery: Any, *, app_status: str | None = None) -> dict[str, Any]:
    """Turn a fan-out result into one note keyed by surface."""
    note: dict[str, Any] = {}
    if app_status:
        note[APP_PROVIDER] = app_status

    if not isinstance(delivery, dict):
        return note

    for item in delivery.get("drafts") or []:
        provider = str(item.get("provider") or "")
        if provider in ("telegram", "whatsapp"):
            note[provider] = "drafted" if item.get("outbox_id") else "failed"

    for item in delivery.get("skipped") or []:
        provider = str(item.get("provider") or "")
        if provider == "whatsapp":
            note[provider] = "window_closed"

    return note


async def approve_turn(
    session: AsyncSession,
    *,
    owner_id: UUID,
    turn_id: Any,
) -> dict[str, Any]:
    """One yes for the whole turn: the app message, and what the channels need.

    The app row is approved here. Channel rows keep their payload-digest gate,
    so this returns each pending draft with its digest for the caller to show
    and approve: a single decision in the UI, without dropping a safety check.
    """
    if not turn_id:
        return {"approved_app": 0, "pending_channels": []}

    app_rows = (
        await session.execute(
            text(
                """
                UPDATE kemet_app_messages
                SET status = 'approved'
                WHERE owner_id = :owner_id
                  AND turn_id = :turn_id
                  AND direction = 'outbound'
                  AND status = 'draft'
                RETURNING id
                """
            ),
            {"owner_id": owner_id, "turn_id": turn_id},
        )
    ).scalars().all()

    pending = (
        await session.execute(
            text(
                """
                SELECT id, provider, payload_digest
                FROM public.kemet_connector_outbox
                WHERE owner_id = :owner_id
                  AND turn_id = :turn_id
                  AND status = 'draft'
                  AND delivery_outcome = 'pending'
                ORDER BY provider
                """
            ),
            {"owner_id": owner_id, "turn_id": turn_id},
        )
    ).mappings().all()

    return {
        "approved_app": len(app_rows),
        "pending_channels": [
            {
                "outbox_id": str(row["id"]),
                "provider": row["provider"],
                "payload_digest": row["payload_digest"],
            }
            for row in pending
        ],
    }
