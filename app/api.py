from __future__ import annotations

import os

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import unified
from app.brain.drafting import BrainService
from app.config import settings
from app.db import get_session
from app.memory_repository import MemoryRepository
from app.security import get_current_user
from app.outbox_repository import (
    OutboxConflict,
    OutboxError,
    OutboxNotFound,
    OutboxRepository,
)


router = APIRouter(prefix="/api", tags=["KEMET Mobile API"])


def _sse_frame(payload: dict) -> str:
    """إطار SSE واحد. مساعد مستقل عشان يُستخدم قبل ما `chunks` تتعرف."""
    import json as _j

    return "data: " + _j.dumps(payload, ensure_ascii=False) + "\n\n"

logger = logging.getLogger(__name__)


def _tool_noise(text: str) -> bool:
    """الرد ده أثر أداة/كود مش كلام للطالب؟

    ١٦ ديسمبر ٢٠٢٦: موديل رخيص رد على «حل ٢س+٥=١٧» بـ
    «Eq(5, 17) · solve(False, x) · النتيجة: []» — أثر مكتبة رياضية
    بالحرف. الطالب مايشوفش ده: بنعتبره رد فاضي وننتقل لمزوّد تاني.
    """
    body = str(text or "").strip()
    if not body:
        return False
    marks = ("Eq(", "solve(", "sympy", "Traceback (most recent call last)",
             "الناتج: []", "النتيجة: []",
             # أشكال أداة JSON كانت بتعدّي للطالب زي ما هي. (١٧ ديسمبر ٢٠٢٦)
             "tool_result:", "\"tool_result\"", "'tool_result'", "محيط المحيط")
    if any(mark in body for mark in marks):
        return True
    # {"status": "ok", "result": {...}} — أثر أداة كامل مش كلام.
    stripped = body.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            payload = json.loads(stripped)
        except Exception:  # noqa: BLE001 — مش JSON صالح، مش أثر أداة
            payload = None
        if isinstance(payload, dict) and (
                "result" in payload or "status" in payload or "tool" in payload):
            return True
    return False


def _strip_marker_prefix(text: str) -> str:
    """يشيل علامة التصعيد من أول النص لو ملزوقة بالرد."""
    body = str(text or "")
    head = body.lstrip()
    for mark in ("[[تصعيد]]", "[تصعيد]", "تصعيد"):
        if head.startswith(mark):
            return head[len(mark):].lstrip(" :\n\u200f-")
    return body


from app.brain.reply_hygiene import strip_soft_refusal as _strip_soft_refusal
from app.brain import answer_gate

ESCALATION_TALK = (
    "مش محتاج تصعيد", "مش محتاجة تصعيد", "لا يحتاج تصعيد", "محتاج تصعيد",
    "مش محتاج تصعيد،", "الجواب مباشر", "[[تصعيد]]", "[تصعيد]",
)


def _strip_escalation_talk(text: str) -> str:
    """يشيل كلام الموديل عن التصعيد من نص الطالب.

    api.py كان بيشيل العلامة لوحدها، فـ«مش محتاج تصعيد، الجواب مباشر» عدّت
    للطالب جوه جملة. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
    """
    body = str(text or "")
    for phrase in ESCALATION_TALK:
        body = body.replace(phrase, "")
    return body.lstrip(" :،,\n\u200f-")


def _escalation_only(text: str) -> bool:
    """الموديل كتب علامة التصعيد لوحدها؟ (بأقواس أو من غيرها).

    ١٦ ديسمبر ٢٠٢٦: الموديل رد «تصعيد» من غير أقواس، والفحص القديم كان
    بيدوّر على العلامة الكاملة، فالكلمة وصلت للطالب كأنها الرد.
    """
    from app import tiers

    body = str(text or "").strip()
    if not body:
        return False
    if body.startswith(tiers.ESCALATION_MARKER):
        return True
    bare = body.replace(tiers.ESCALATION_MARKER, "")
    for ch in "[]\u00ab\u00bb\"'":
        bare = bare.replace(ch, "")
    return bare.strip() == tiers.ESCALATION_MARKER.strip("[]").strip()


# ١٧ ديسمبر ٢٠٢٦ — دي كانت تالت جملة بتخفي فشل المزوّدين بنفس الغموض:
# «مش قادر أطلع رد دلوقتي» بتقراها الطالب «التطبيق بايظ» ومش عارف السبب.
# دلوقتي بتقول السبب: الخدمة مشغولة، مش إن السؤال غلط ولا إننا مش عارفين.
EMPTY_REPLY_LINE = "مش قادر أرد دلوقتي، جرّب تاني."


def _rag_corrections(text: str, rag_hits: list[dict],
                     question: str = "") -> tuple[str, list[dict]]:
    """تصحيح الرد بعد ما ينزل: استشهادات مش في المصادر، وبعدها أرقام مش في المصادر.

    ترجّع (النص بعد التصحيح، إطارات التصحيح بالترتيب) — كل إطار بيتدفّق
    كـcorrection، فاللي المستخدم شافه بيتظبط مش بيتبعت من الأول.
    """
    from app.brain import quote_check

    fixes: list[dict] = []
    current = str(text or "")
    quote_fix = quote_check.verify(current, rag_hits)
    if quote_fix:
        current = quote_fix["text"]
        fixes.append({
            "text": current,
            "struck": [item["marker"] for item in quote_fix["removed"]],
            "note": quote_fix["note"],
        })
    # الأرقام: جملة فيها رقم مالوش أصل في المقاطع بتتشال قبل ما توصل.
    numbers_fix = quote_check.verify_numbers(current, rag_hits)
    if numbers_fix:
        current = numbers_fix["text"]
        fixes.append({
            "text": current,
            "struck": numbers_fix["numbers"],
            "note": numbers_fix["note"],
        })
    # رقم صفحة مش في المقاطع: نفس قاعدة مسار الكتاب. (١٧ ديسمبر ٢٠٢٦)
    pages_fix = quote_check.verify_pages(current, rag_hits, question)
    if pages_fix:
        current = pages_fix["text"]
        fixes.append({
            "text": current,
            "struck": pages_fix["pages"],
            "note": pages_fix["note"],
        })
    return current, fixes


def _owner_id(user: Any) -> UUID:
    value = getattr(user, "id", None)
    if value is None:
        raise HTTPException(
            status_code=401,
            detail={
                "error": {
                    "code": "unauthenticated",
                    "message": "Authentication is required.",
                }
            },
        )
    return UUID(str(value))


def _error(
    code: str,
    message: str,
    http_status: int,
) -> HTTPException:
    return HTTPException(
        status_code=http_status,
        detail={
            "error": {
                "code": code,
                "message": message,
            }
        },
    )


def _field(record: Any, name: str, default=None):
    if isinstance(record, dict):
        return record.get(name, default)
    if hasattr(record, name):
        return getattr(record, name)
    try:
        return record[name]
    except (KeyError, TypeError, IndexError):
        return default


def _iso(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _message_text(payload: Any) -> str:
    if not isinstance(payload, dict):
        return ""
    value = payload.get("text")
    return value if isinstance(value, str) else ""


_MEDIA_KINDS = {"image", "document", "audio", "voice", "video", "sticker"}


def _media_json(kind, *, filename=None, mime=None, size=None):
    """What arrived or was sent as a file. The bytes are not stored for
    inbound messages yet, only what the provider told us about them."""
    if kind not in _MEDIA_KINDS:
        return None
    return {
        "kind": kind,
        "filename": filename,
        "mime_type": mime,
        "byte_size": size,
    }


def _message_json(row: Any) -> dict:
    payload = _field(row, "payload", {}) or {}

    return {
        "id": str(_field(row, "id")),
        "conversation_id": str(_field(row, "recipient_id")),
        "provider": _field(row, "provider"),
        "message_kind": _field(row, "message_kind"),
        "text": _message_text(payload)
        or (
            payload.get("caption", "")
            if isinstance(payload, dict) and payload.get("media_id")
            else ""
        ),
        "status": _field(row, "status"),
        "delivery_outcome": _field(row, "delivery_outcome"),
        "provider_message_id": _field(row, "provider_message_id"),
        "created_at": _iso(_field(row, "created_at")),
        "sent_at": _iso(_field(row, "sent_at")),
        "direction": "outbound",
        "media": _media_json(
            _field(row, "message_kind"),
            filename=payload.get("filename") if isinstance(payload, dict) else None,
            mime=payload.get("mime_type") if isinstance(payload, dict) else None,
            size=payload.get("byte_size") if isinstance(payload, dict) else None,
        ),
        "template_name": (
            payload.get("name")
            if _field(row, "message_kind") == "template"
            and isinstance(payload, dict)
            else None
        ),
    }


def _inbound_json(row: Any) -> dict:
    return {
        "id": str(_field(row, "id")),
        "conversation_id": str(_field(row, "recipient_id")),
        "provider": _field(row, "provider"),
        "message_kind": _field(row, "message_kind"),
        "text": _field(row, "body") or _field(row, "transcript") or "",
        "transcript": _field(row, "transcript"),
        "status": "received",
        "delivery_outcome": None,
        "provider_message_id": _field(row, "provider_message_id"),
        "created_at": _iso(_field(row, "created_at")),
        "sent_at": None,
        "direction": "inbound",
        "media": _media_json(
            _field(row, "message_kind"),
            filename=_field(row, "media_filename"),
            mime=_field(row, "media_mime"),
            size=_field(row, "media_size"),
        ),
        "template_name": None,
    }


class DraftRequest(BaseModel):
    connector_account_id: UUID
    recipient_id: UUID
    provider: str = Field(min_length=1, max_length=32)
    message_kind: str = Field(min_length=1, max_length=32)
    payload: dict
    idempotency_key: str = Field(min_length=8, max_length=200)


class DraftReplyRequest(BaseModel):
    instruction: str | None = Field(default=None, max_length=500)


class ApproveRequest(BaseModel):
    expected_payload_digest: str = Field(min_length=32, max_length=128)


class SendTextRequest(BaseModel):
    connector_account_id: UUID
    recipient_id: UUID
    provider: str = Field(min_length=1, max_length=32)
    text: str = Field(min_length=1, max_length=4096)
    idempotency_key: str = Field(min_length=8, max_length=200)


def _validate_provider(provider: str):
    if provider not in {"telegram", "whatsapp"}:
        raise _error(
            "invalid_provider",
            "Provider must be telegram or whatsapp.",
            400,
        )


def _validate_message_kind(message_kind: str):
    if message_kind not in {"text", "template"}:
        raise _error(
            "invalid_message_kind",
            "Unsupported message kind.",
            400,
        )


async def _get_owner_recipient(
    session: AsyncSession,
    *,
    owner_id: UUID,
    recipient_id: UUID,
):
    result = await session.execute(
        text(
            """
            SELECT id, owner_id, connector_account_id, provider,
                   display_name, provider_recipient_id
            FROM kemet_trusted_recipients
            WHERE id = :recipient_id
              AND owner_id = :owner_id
              AND revoked_at IS NULL
            """
        ),
        {
            "recipient_id": recipient_id,
            "owner_id": owner_id,
        },
    )
    return result.mappings().first()


async def _person_conversations(
    session: AsyncSession,
    *,
    owner_id: UUID,
    limit: int,
    before: datetime | None,
):
    """
    One row per person, not per channel.

    Every trusted recipient carries the person it belongs to (its own id when
    nobody linked it), so a question answered on WhatsApp and Telegram shows
    as one conversation with the channels it reached.
    """
    result = await session.execute(
        text(
            """
            WITH recipients AS (
                SELECT
                    id,
                    connector_account_id,
                    provider,
                    display_name,
                    COALESCE(person_id, id) AS person_id
                FROM public.kemet_trusted_recipients
                WHERE owner_id = :owner_id
                  AND revoked_at IS NULL
            ),
            messages AS (
                SELECT
                    r.person_id,
                    r.provider,
                    o.id AS message_id,
                    o.message_kind,
                    o.payload,
                    o.status,
                    o.delivery_outcome,
                    o.provider_message_id,
                    o.created_at,
                    o.sent_at,
                    'outbound'::text AS direction
                FROM recipients AS r
                JOIN public.kemet_connector_outbox AS o
                  ON o.recipient_id = r.id
                 AND o.owner_id = :owner_id
                UNION ALL
                SELECT
                    r.person_id,
                    r.provider,
                    i.id,
                    i.message_kind,
                    jsonb_build_object(
                        'text',
                        COALESCE(i.body, i.transcript, '')
                    ),
                    'received'::text,
                    NULL::text,
                    i.provider_message_id,
                    i.created_at,
                    NULL::timestamptz,
                    'inbound'::text
                FROM recipients AS r
                JOIN public.kemet_inbound_messages AS i
                  ON i.recipient_id = r.id
                 AND i.owner_id = :owner_id
            ),
            newest AS (
                SELECT DISTINCT ON (person_id) *
                FROM messages
                ORDER BY person_id, created_at DESC, message_id DESC
            )
            SELECT
                n.person_id,
                n.provider,
                n.message_id,
                n.message_kind,
                n.payload,
                n.status,
                n.delivery_outcome,
                n.provider_message_id,
                n.created_at,
                n.sent_at,
                n.direction
            FROM newest AS n
            WHERE (
                CAST(:before AS timestamptz) IS NULL
                OR n.created_at < CAST(:before AS timestamptz)
            )
            ORDER BY n.created_at DESC, n.message_id DESC
            LIMIT :limit
            """
        ),
        {"owner_id": owner_id, "before": before, "limit": limit},
    )

    rows = result.mappings().all()

    channel_rows = (
        await session.execute(
            text(
                """
                SELECT
                    COALESCE(person_id, id) AS person_id,
                    id,
                    provider,
                    connector_account_id,
                    display_name,
                    provider_recipient_id
                FROM public.kemet_trusted_recipients
                WHERE owner_id = :owner_id
                  AND revoked_at IS NULL
                ORDER BY
                    CASE provider WHEN 'telegram' THEN 0 ELSE 1 END,
                    created_at
                """
            ),
            {"owner_id": owner_id},
        )
    ).mappings().all()

    by_person: dict[str, list[dict]] = {}
    seen_channels: set[tuple[str, tuple[str, str]]] = set()
    for channel in channel_rows:
        # One entry per reachable channel: two rows for the same number would
        # otherwise show as two channels in the same conversation.
        key = (str(channel["person_id"]), unified.channel_key(
            channel["provider"], channel["provider_recipient_id"]
        ))
        if key in seen_channels:
            continue
        seen_channels.add(key)
        by_person.setdefault(str(channel["person_id"]), []).append(dict(channel))

    items = []
    for row in rows:
        channels = by_person.get(str(row["person_id"]), [])
        primary = channels[0] if channels else None

        items.append(
            {
                "id": str(row["person_id"]),
                "person_id": str(row["person_id"]),
                "recipient_id": str(primary["id"]) if primary else None,
                "connector_account_id": (
                    str(primary["connector_account_id"]) if primary else None
                ),
                "provider": primary["provider"] if primary else row["provider"],
                "title": (
                    "كيميت"
                    if str(row["person_id"]) == str(owner_id)
                    else (primary or {}).get("display_name") or "محادثة"
                ),
                "unified": True,
                "channels": [
                    {
                        "recipient_id": str(channel["id"]),
                        "provider": channel["provider"],
                        "connector_account_id": str(
                            channel["connector_account_id"]
                        ),
                    }
                    for channel in channels
                ],
                "last_message": {
                    "id": str(row["message_id"]),
                    "text": _message_text(row["payload"]),
                    "message_kind": row["message_kind"],
                    "status": row["status"],
                    "delivery_outcome": row["delivery_outcome"],
                    "provider_message_id": row["provider_message_id"],
                    "created_at": _iso(row["created_at"]),
                    "direction": row["direction"],
                },
                "updated_at": _iso(row["created_at"]),
            }
        )

    next_before = None
    if len(items) == limit:
        oldest = min(row["created_at"] for row in rows)
        next_before = _iso(oldest)

    return {"items": items, "next_before": next_before}


async def _person_thread(
    session: AsyncSession,
    *,
    owner_id: UUID,
    person_id: UUID,
    limit: int,
    before: datetime | None,
    before_id: UUID | None,
):
    """
    The whole thread with one person: both channels, in one list.

    Returns None when the id is not a person this owner has, so the caller
    keeps its existing not-found behaviour.
    """
    channels = await unified.channels_for_person(
        session,
        owner_id=owner_id,
        person_id=person_id,
    )
    if not channels:
        return None

    result = await session.execute(
        text(
            """
            WITH person_recipients AS (
                SELECT id
                FROM public.kemet_trusted_recipients
                WHERE owner_id = :owner_id
                  AND COALESCE(person_id, id) = :person_id
                  AND revoked_at IS NULL
            )
            SELECT *
            FROM (
                SELECT
                    o.id,
                    o.recipient_id,
                    o.provider,
                    o.message_kind,
                    o.payload,
                    o.status,
                    o.delivery_outcome,
                    o.provider_message_id,
                    o.created_at,
                    o.sent_at,
                    'outbound'::text AS direction,
                    NULL::text AS body,
                    NULL::text AS transcript,
                    NULL::text AS media_mime,
                    NULL::bigint AS media_size,
                    NULL::text AS media_filename
                FROM public.kemet_connector_outbox AS o
                WHERE o.owner_id = :owner_id
                  AND o.recipient_id IN (
                      SELECT id FROM person_recipients
                  )
                UNION ALL
                SELECT
                    i.id,
                    i.recipient_id,
                    i.provider,
                    i.message_kind,
                    NULL::jsonb,
                    'received'::text,
                    NULL::text,
                    i.provider_message_id,
                    i.created_at,
                    NULL::timestamptz,
                    'inbound'::text,
                    i.body,
                    i.transcript,
                    i.media_mime,
                    i.media_size,
                    i.media_filename
                FROM public.kemet_inbound_messages AS i
                WHERE i.owner_id = :owner_id
                  AND i.recipient_id IN (
                      SELECT id FROM person_recipients
                  )
            ) AS thread
            WHERE (
                CAST(:before AS timestamptz) IS NULL
                OR (created_at, id) < (
                    CAST(:before AS timestamptz),
                    COALESCE(
                        :before_id,
                        '00000000-0000-0000-0000-000000000000'::uuid
                    )
                )
            )
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
            """
        ),
        {
            "owner_id": owner_id,
            "person_id": person_id,
            "before": before,
            "before_id": before_id,
            "limit": limit,
        },
    )

    rows = result.mappings().all()

    items = [
        _inbound_json(row) if row["direction"] == "inbound" else _message_json(row)
        for row in rows
    ]
    items.sort(key=lambda item: (item["created_at"] or "", item["id"]))

    return {
        "conversation_id": str(person_id),
        "unified": True,
        "delivery": await _turn_delivery(
            session,
            owner_id=owner_id,
            person_id=person_id,
            limit=limit,
        ),
        "channels": [
            {
                "provider": channel["provider"],
                "recipient_id": str(channel["id"]),
            }
            for channel in channels
        ],
        "items": items,
        "next_before": (
            _iso(rows[-1]["created_at"]) if len(rows) == limit else None
        ),
        "next_before_id": (
            str(rows[-1]["id"]) if len(rows) == limit else None
        ),
    }


async def _turn_delivery(
    session: AsyncSession,
    *,
    owner_id: UUID,
    person_id: UUID,
    limit: int,
) -> list[dict[str, Any]]:
    """What each recent turn was delivered on, and what it skipped.

    The fan-out writes one draft per channel of the person and records a skip
    with its reason when a channel cannot take the reply at all - WhatsApp
    outside the 24-hour service window is the one that happens. The turn row
    kept that note and nothing read it, so the app showed a question with no
    sign that one surface never received the answer, and a working skip looked
    like a fault. Nothing here changes a reply; it only shows what happened.
    """
    rows = (
        await session.execute(
            text(
                """
                SELECT id, status, delivery_note, created_at, answered_at
                FROM public.kemet_turns
                WHERE owner_id = :owner_id
                  AND person_id = :person_id
                ORDER BY created_at DESC
                LIMIT :limit
                """
            ),
            {
                "owner_id": owner_id,
                "person_id": person_id,
                "limit": limit,
            },
        )
    ).mappings().all()

    turns: list[dict[str, Any]] = []
    for row in rows:
        note = row["delivery_note"] or {}
        if isinstance(note, str):
            try:
                note = json.loads(note)
            except ValueError:
                note = {}
        channels: list[dict[str, Any]] = []
        for draft in note.get("drafts", []) or []:
            if not isinstance(draft, dict):
                continue
            channels.append(
                {
                    "provider": draft.get("provider"),
                    "recipient_id": draft.get("recipient_id"),
                    "status": draft.get("status") or "drafted",
                    "reason": draft.get("error"),
                }
            )
        for skip in note.get("skipped", []) or []:
            if not isinstance(skip, dict):
                continue
            channels.append(
                {
                    "provider": skip.get("provider"),
                    "recipient_id": skip.get("recipient_id"),
                    "status": "skipped",
                    "reason": skip.get("reason"),
                }
            )
        turns.append(
            {
                "turn_id": str(row["id"]),
                "status": row["status"],
                "at": _iso(row["created_at"]),
                "answered_at": _iso(row["answered_at"])
                if row["answered_at"]
                else None,
                "channels": channels,
            }
        )
    return turns


async def _get_owner_message(
    session: AsyncSession,
    *,
    owner_id: UUID,
    message_id: UUID,
):
    result = await session.execute(
        text(
            """
            SELECT *
            FROM kemet_connector_outbox
            WHERE id = :message_id
              AND owner_id = :owner_id
            """
        ),
        {
            "message_id": message_id,
            "owner_id": owner_id,
        },
    )
    return result.mappings().first()


# ---------------------------------------------------------------------------
# تتبّع مراحل الدور: عشان نعرف فين الطلب بيعلّق بالظبط من غير وصول للوجز.
# (١٧ ديسمبر ٢٠٢٦ — طلب مرفق بيعلّق من غير أي فريم، ومفيش مزوّد بيتنادى.)
_LAST_TURN: dict = {}
# سجل آخر ١٢ دور بمراحلهم: الدفعة الواحدة عشر أدوار، فآخر دور لوحده مش
# كفاية — الدور اللي اتأخر هو اللي بيحكي فين الوقت اتصرف.
# (١٧ ديسمبر ٢٠٢٦ — سطر الانتظار طلع عند ١٤ث في الدفعة بدل ١٫٧ث.)
import collections as _collections
import contextvars as _contextvars

_TURN_TRACES: "_collections.deque" = _collections.deque(maxlen=12)
_TRACE_VAR: "_contextvars.ContextVar" = _contextvars.ContextVar(
    "kemet_turn_trace", default=None)


def _new_turn_trace() -> dict:
    trace: dict = {}
    try:
        _TURN_TRACES.append(trace)
        _TRACE_VAR.set(trace)
    except Exception:  # noqa: BLE001 — التتبّع مايكسرش الرد
        pass
    return trace


def _sharia_branch(branch: str, question: str, hits, subject: str = "") -> None:
    """يسجّل أي بوابة شرعية رفضت — عشان /health يقول السبب بدل التخمين."""
    try:
        from app.brain import turn_debug

        top = 0.0
        for hit in list(hits or [])[:5]:
            try:
                top = max(top, float(hit.get("rank") or 0))
            except (TypeError, ValueError):
                continue
        # ملاحظة البوابة بتكتب فوق ملاحظة الاسترجاع، فبنشيل معاها اللي
        # الاسترجاع قاله — وإلا بنفقد دليل «كام مقطع عدّى ومادة إيه».
        previous = turn_debug.state()
        turn_debug.note(stage="sharia_gate", branch=branch,
                        subject=subject or previous.get("subject", ""),
                        hits=len(list(hits or [])),
                        kept=previous.get("kept"),
                        kept_subjects=previous.get("kept_subjects"),
                        kept_docs=previous.get("kept_docs"),
                        top_rank=round(top, 4), question=str(question)[:80])
    except Exception:  # noqa: BLE001 — التشخيص مايكسرش الرد
        pass


def _turn_stage(name: str, started: float | None = None, **extra) -> None:
    try:
        import time as _t

        now = _t.monotonic()
        _LAST_TURN["stage"] = name
        _LAST_TURN["at"] = round(now, 3)
        trace = _TRACE_VAR.get()
        if started is not None:
            _LAST_TURN.setdefault("stages", []).append(
                {"stage": name, "ms": int((now - started) * 1000)})
            if trace is not None:
                trace.setdefault("stages", []).append(
                    {"stage": name, "ms": int((now - started) * 1000)})
        if extra:
            _LAST_TURN.setdefault("extra", {}).update(extra)
            if trace is not None:
                trace.setdefault("extra", {}).update(extra)
    except Exception:  # noqa: BLE001 — التتبّع مايكسرش الرد
        pass


@router.get("/cache/daily-line")
async def cache_daily_line(hours: int = 24,
                           session: AsyncSession = Depends(get_session)):
    """السطر اليومي للمالك (§6): أرقام بس، ومفيش نص سؤال."""
    from app.brain import answer_cache

    numbers = await answer_cache.daily_numbers(
        session, hours=max(1, min(int(hours or 24), 720)))
    return {"line": answer_cache.daily_line(numbers), "numbers": numbers}


@router.get("/cache/stats")
async def cache_stats(hours: int = 24, session: AsyncSession = Depends(get_session)):
    """نسبة تكرار الأسئلة من سجل الكاش — أرقام بس، مفيش نص سؤال ولا مالك.

    ١٧ ديسمبر ٢٠٢٦: ده قياس المرحلة اللي قبل البناء (مواصفات §6 و§7).
    """
    from app.brain import answer_cache

    return await answer_cache.stats(session, hours=max(1, min(int(hours or 24), 720)))


@router.get("/health/last-turn")
async def health_last_turn():
    """آخر ١٢ دور بمراحلهم — للمالك، ومفيش فيها نص رسالة."""
    return {"current": dict(_LAST_TURN),
            "turns": [dict(t) for t in list(_TURN_TRACES)]}


@router.get("/health")
async def health():
    return {
        "ok": True,
        "service": "kemet-api",
    }


@router.post(
    "/messages/drafts",
    status_code=status.HTTP_201_CREATED,
)
async def create_message_draft(
    body: DraftRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    _validate_provider(body.provider)
    _validate_message_kind(body.message_kind)

    if body.message_kind == "text":
        if not isinstance(body.payload.get("text"), str):
            raise _error(
                "invalid_payload",
                "Text messages require payload.text.",
                400,
            )
        if not body.payload["text"].strip():
            raise _error(
                "invalid_payload",
                "Message text cannot be empty.",
                400,
            )

    try:
        repository = OutboxRepository(session)
        created = await repository.create_draft(
            owner_id=owner_id,
            connector_account_id=body.connector_account_id,
            recipient_id=body.recipient_id,
            provider=body.provider,
            message_kind=body.message_kind,
            payload=body.payload,
            idempotency_key=body.idempotency_key,
        )

        await session.commit()

        return {
            "id": str(_field(created, "id")),
            "status": _field(created, "status", "draft"),
            "delivery_outcome": _field(
                created,
                "delivery_outcome",
                "pending",
            ),
            "payload_digest": _field(created, "payload_digest"),
        }

    except OutboxConflict as exc:
        await session.rollback()
        raise _error("outbox_conflict", str(exc), 409)
    except OutboxNotFound as exc:
        await session.rollback()
        raise _error("not_found", str(exc), 404)
    except OutboxError as exc:
        await session.rollback()
        raise _error("outbox_error", str(exc), 400)


@router.post("/messages/{message_id}/approve")
async def approve_message(
    message_id: UUID,
    body: ApproveRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    repository = OutboxRepository(session)

    try:
        result = await repository.approve(
            owner_id=owner_id,
            outbox_id=message_id,
            expected_payload_digest=body.expected_payload_digest,
        )
        await session.commit()

        row = await _get_owner_message(
            session,
            owner_id=owner_id,
            message_id=message_id,
        )

        return {
            "id": str(message_id),
            "status": _field(row, "status", "approved"),
            "delivery_outcome": _field(
                row,
                "delivery_outcome",
                "pending",
            ),
        }

    except OutboxNotFound as exc:
        await session.rollback()
        raise _error("not_found", str(exc), 404)
    except OutboxConflict as exc:
        await session.rollback()
        raise _error("outbox_conflict", str(exc), 409)
    except OutboxError as exc:
        await session.rollback()
        raise _error("outbox_error", str(exc), 400)


@router.post(
    "/messages",
    status_code=status.HTTP_202_ACCEPTED,
)
async def send_text_message(
    body: SendTextRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    _validate_provider(body.provider)

    if not body.text.strip():
        raise _error(
            "invalid_text",
            "Message text cannot be empty.",
            400,
        )

    repository = OutboxRepository(session)

    try:
        created = await repository.create_draft(
            owner_id=owner_id,
            connector_account_id=body.connector_account_id,
            recipient_id=body.recipient_id,
            provider=body.provider,
            message_kind="text",
            payload={"text": body.text},
            idempotency_key=body.idempotency_key,
        )

        message_id = UUID(str(_field(created, "id")))
        payload_digest = _field(created, "payload_digest")

        if not payload_digest:
            raise _error(
                "missing_payload_digest",
                "The outbox did not return a payload digest.",
                500,
            )

        await repository.approve(
            owner_id=owner_id,
            outbox_id=message_id,
            expected_payload_digest=payload_digest,
        )

        await session.commit()

        row = await _get_owner_message(
            session,
            owner_id=owner_id,
            message_id=message_id,
        )

        return {
            "id": str(message_id),
            "status": _field(row, "status", "approved"),
            "delivery_outcome": _field(
                row,
                "delivery_outcome",
                "pending",
            ),
        }

    except OutboxNotFound as exc:
        await session.rollback()
        raise _error("not_found", str(exc), 404)
    except OutboxConflict as exc:
        await session.rollback()
        raise _error("outbox_conflict", str(exc), 409)
    except OutboxError as exc:
        await session.rollback()
        raise _error("outbox_error", str(exc), 400)


@router.get("/conversations")
async def list_conversations(
    limit: int = Query(default=50, ge=1, le=100),
    before: datetime | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)

    if unified.enabled(settings):
        try:
            return await _person_conversations(
                session,
                owner_id=owner_id,
                limit=limit,
                before=before,
            )
        except Exception as exc:  # the per-recipient list must still load
            logger.warning(
                "unified conversation list failed, falling back: %s",
                type(exc).__name__,
            )
            await session.rollback()

    result = await session.execute(
        text(
            """
            WITH outbound AS (
                SELECT
                    r.id AS recipient_id,
                    o.id AS message_id,
                    o.message_kind,
                    o.payload,
                    o.status,
                    o.delivery_outcome,
                    o.provider_message_id,
                    o.created_at,
                    o.sent_at,
                    'outbound'::text AS direction,
                    ROW_NUMBER() OVER (
                        PARTITION BY r.id
                        ORDER BY o.created_at DESC, o.id DESC
                    ) AS rn
                FROM kemet_trusted_recipients AS r
                JOIN kemet_connector_outbox AS o
                  ON o.recipient_id = r.id
                 AND o.owner_id = r.owner_id
                 AND o.connector_account_id = r.connector_account_id
                WHERE r.owner_id = :owner_id
                  AND r.revoked_at IS NULL
            ),
            inbound AS (
                SELECT
                    r.id AS recipient_id,
                    i.id AS message_id,
                    i.message_kind,
                    jsonb_build_object(
                        'text',
                        COALESCE(i.body, i.transcript, '')
                    ) AS payload,
                    'received'::text AS status,
                    NULL::text AS delivery_outcome,
                    i.provider_message_id,
                    i.created_at,
                    NULL::timestamptz AS sent_at,
                    'inbound'::text AS direction,
                    ROW_NUMBER() OVER (
                        PARTITION BY r.id
                        ORDER BY i.created_at DESC, i.id DESC
                    ) AS rn
                FROM kemet_trusted_recipients AS r
                JOIN kemet_inbound_messages AS i
                  ON i.recipient_id = r.id
                 AND i.owner_id = r.owner_id
                 AND i.connector_account_id = r.connector_account_id
                WHERE r.owner_id = :owner_id
                  AND r.revoked_at IS NULL
            ),
            latest AS (
                SELECT * FROM outbound WHERE rn = 1
                UNION ALL
                SELECT * FROM inbound WHERE rn = 1
            ),
            newest AS (
                SELECT DISTINCT ON (recipient_id) *
                FROM latest
                ORDER BY recipient_id, created_at DESC, message_id DESC
            )
            SELECT
                n.recipient_id,
                n.message_id,
                n.message_kind,
                n.payload,
                n.status,
                n.delivery_outcome,
                n.provider_message_id,
                n.created_at,
                n.sent_at,
                n.direction,
                r.connector_account_id,
                r.provider,
                r.display_name
            FROM newest AS n
            JOIN kemet_trusted_recipients AS r
              ON r.id = n.recipient_id
            WHERE (
                CAST(:before AS timestamptz) IS NULL
                OR n.created_at < CAST(:before AS timestamptz)
            )
            ORDER BY n.created_at DESC, n.message_id DESC
            LIMIT :limit
            """
        ),
        {
            "owner_id": owner_id,
            "before": before,
            "limit": limit,
        },
    )

    rows = result.mappings().all()

    items = []
    for row in rows:
        last_message = {
            "id": str(row["message_id"]),
            "text": _message_text(row["payload"]),
            "message_kind": row["message_kind"],
            "status": row["status"],
            "delivery_outcome": row["delivery_outcome"],
            "provider_message_id": row["provider_message_id"],
            "created_at": _iso(row["created_at"]),
        }

        items.append(
            {
                "id": str(row["recipient_id"]),
                "recipient_id": str(row["recipient_id"]),
                "connector_account_id": str(
                    row["connector_account_id"]
                ),
                "provider": row["provider"],
                "title": row["display_name"] or "Conversation",
                "last_message": last_message,
                "updated_at": _iso(row["created_at"]),
            }
        )

    # The page is ordered by recipient, so the only cursor that can continue
    # it is the oldest last-message time on this page. Without it the client
    # could never ask for the next page.
    next_before = None
    if len(items) == limit:
        oldest = min(row["created_at"] for row in rows)
        next_before = _iso(oldest)

    return {
        "items": items,
        "next_before": next_before,
    }


@router.get("/conversations/{conversation_id}/messages")
async def read_conversation(
    conversation_id: UUID,
    limit: int = Query(default=50, ge=1, le=100),
    before: datetime | None = None,
    before_id: UUID | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)

    if unified.enabled(settings):
        try:
            thread = await _person_thread(
                session,
                owner_id=owner_id,
                person_id=conversation_id,
                limit=limit,
                before=before,
                before_id=before_id,
            )
        except Exception as exc:  # the per-recipient thread must still load
            logger.warning(
                "unified conversation thread failed, falling back: %s",
                type(exc).__name__,
            )
            await session.rollback()
            thread = None
        if thread is not None:
            return thread

    recipient = await _get_owner_recipient(
        session,
        owner_id=owner_id,
        recipient_id=conversation_id,
    )
    if recipient is None:
        raise _error(
            "conversation_not_found",
            "Conversation was not found.",
            404,
        )

    result = await session.execute(
        text(
            """
            SELECT *
            FROM kemet_connector_outbox
            WHERE owner_id = :owner_id
              AND recipient_id = :recipient_id
              AND connector_account_id = :account_id
              AND (
                    CAST(:before AS timestamptz) IS NULL
                    OR (created_at, id) < (
                        CAST(:before AS timestamptz),
                        COALESCE(
                            :before_id,
                            '00000000-0000-0000-0000-000000000000'::uuid
                        )
                    )
              )
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
            """
        ),
        {
            "owner_id": owner_id,
            "recipient_id": conversation_id,
            "account_id": recipient["connector_account_id"],
            "before": before,
            "before_id": before_id,
            "limit": limit,
        },
    )

    rows = result.mappings().all()

    # Inbound messages belong in the same thread: they are what opens the
    # WhatsApp service window, so the app has to show them next to the
    # replies they allow.
    inbound_result = await session.execute(
        text(
            """
            SELECT id, recipient_id, provider, message_kind, body,
                   provider_message_id, provider_event_at, created_at,
                   media_mime, media_size, media_filename,
                   transcript
            FROM public.kemet_inbound_messages
            WHERE owner_id = :owner_id
              AND recipient_id = :recipient_id
              AND connector_account_id = :account_id
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
            """
        ),
        {
            "owner_id": owner_id,
            "recipient_id": conversation_id,
            "account_id": recipient["connector_account_id"],
            "limit": limit,
        },
    )

    items = [_message_json(row) for row in rows]
    items.extend(
        _inbound_json(row)
        for row in inbound_result.mappings().all()
    )
    items.sort(key=lambda item: (item["created_at"] or "", item["id"]))

    return {
        "conversation_id": str(conversation_id),
        "items": items,
        "next_before": (
            _iso(rows[-1]["created_at"])
            if len(rows) == limit
            else None
        ),
        # Messages sharing the cursor timestamp would be skipped by a
        # timestamp-only cursor, so the id is returned with it.
        "next_before_id": (
            str(rows[-1]["id"])
            if len(rows) == limit
            else None
        ),
    }


# ---------------------------------------------------------------------------
# المهام: مصدر الحقيقة على السيرفر، والديسكتوب عميل على نفس المسارات.
# ---------------------------------------------------------------------------


@router.get("/tasks")
async def list_user_tasks(
    status: str | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """كل مهام المالك، مجمّعة زي ما الشاشة بتقراها."""
    from app import user_tasks

    owner_id = _owner_id(user)
    tasks = await user_tasks.list_tasks(session, owner_id=owner_id, status=status)
    groups = user_tasks.grouped(tasks, now=datetime.now(timezone.utc))
    return {"items": tasks, "groups": groups}


@router.post("/tasks")
async def create_user_task(
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """إضافة مهمة. جملة عربية بتتحول لمهمة، والوقت الغامض بيرجع سؤال."""
    from app import user_tasks

    owner_id = _owner_id(user)
    body = payload or {}
    title = str(body.get("title") or "").strip()
    due_at = body.get("due_at")
    priority = str(body.get("priority") or "normal")

    if not title:
        raise HTTPException(status_code=400, detail="المهمة محتاجة عنوان")

    # الوقت بيتسجل بس لما ييجي صريح. الجملة العربية فيها «بكرة» بتتحسب على
    # الشاشة؛ هنا مفيش تحويل تقريبي لطابع زمني، عشان مفيش وقت مخترع.

    try:
        task = await user_tasks.add_task(
            session,
            owner_id=owner_id,
            title=title,
            due_at=due_at,
            priority=priority,
            source=str(body.get("source") or "app"),
        )
    except user_tasks.TaskRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    await session.commit()
    return task


# ---------------------------------------------------------------------------
# الأدوات: قراءة بس، وتنفيذ حقيقي (مش mock).
# ---------------------------------------------------------------------------


@router.get("/tools")
async def list_tools(user=Depends(get_current_user)):
    """الأدوات المتاحة. كلها قراءة — مفيش أداة كتابة أو إرسال أو دفع."""
    from app import tool_executor

    return {"tools": tool_executor.catalogue()}


@router.get("/skills")
async def list_skills(user=Depends(get_current_user)):
    """المهارات: الشغالة اللي الوكيل بيشوفها، المخفية ومتطلباتها الناقصة، والمكسورة وسببها.

    الفلترة بتحصل قبل ما الوكيل يشوف حاجة: الـskill اللي متغيّر بيئته أو جسره
    مش موجود مابيدخلش البرومبت أصلاً، والـSKILL.md المكسور بيفضل ظاهر هنا
    بسببه بدل ما يختفي.
    """
    import os

    from app import skills as skills_module

    # الجسور = الأدوات المسجّلة فعلًا؛ مهارة محتاجة أداة مش موجودة بتتشال قبل البرومبت.
    from app import tool_executor

    bridges = sorted(tool_executor.TOOLS)
    return skills_module.catalogue(
        skills_module.default_root(), env=os.environ, bridges=bridges)


@router.post("/tools/{name}")
async def run_tool_endpoint(
    name: str,
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """تنفيذ أداة قراءة ورد عربي موحّد.

    الفشل بيرجع 200 مع `ok=false` ورسالة عربية، والنص التقني في `technical`
    للسجل بس — عشان الواجهة تعرض جملة مفهومة مش stack trace.
    """
    import time as _time

    from app import tool_log, tool_runner

    started = _time.monotonic()
    result = await tool_runner.run_read_tool(name, payload or {})
    elapsed_ms = int((_time.monotonic() - started) * 1000)
    await tool_log.record(
        session,
        owner_id=_owner_id(user),
        tool=name,
        ok=bool(result.get("ok")),
        duration_ms=elapsed_ms,
        error_kind="" if result.get("ok") else str(result.get("message") or "")[:80],
    )
    return result


# سقف زمن قراءة الملف المرفق (استخراج نص + OCR) قبل ما الموديل يبدأ.
EXTRACT_SECONDS = 12.0


def _unreadable_note(name: str, kind: str) -> str:
    """سطر صادق عن ملف مافيهوش نص: الصورة نفسها بتروح للموديل، مش بتتشال."""
    from app import vision as _vision_availability

    if kind == "image" and _vision_availability.available_entry() is not None:
        return f"{name}: مفيش نص مقروء فيه — هبعت الصورة نفسها للموديل."
    return f"{name}: مفيش نص مقروء فيه — مش هبعت للموديل حاجة منه."


async def _attachment_context(session, owner_id, media_ids) -> tuple[str, str]:
    """نص الملفات المرفقة + سطر يقول للمستخدم إيه اللي اتقرا فعلًا.

    الرفع بيحفظ الملف؛ هنا بنقراه ونحوّله لنص قبل الموديل. الصورة اللي مفيش
    فيها نص بتتقال صريح — ممنوع ندّي إحساس إننا قريناها.
    """
    from app import extract as extract_module
    from app.brain import doc_summary
    from app.media import MediaError, MediaStore

    store = MediaStore(session, data_dir=settings.data_dir)
    texts: list[str] = []
    notes: list[str] = []
    for raw in list(media_ids)[:5]:
        try:
            media_id = UUID(str(raw))
        except (TypeError, ValueError):
            continue
        try:
            record, data = await store.read(
                owner_id=owner_id, media_id=media_id, expected_sha256=None
            )
        except MediaError:
            continue
        # المستندات بتتقرا كاملة (مش مقطوعة عند ١٢ ألف) عشان تتلخّص على أجزاء.
        mime = str(record["mime_type"])
        is_document = mime.startswith("application/") and (
            "word" in mime or "sheet" in mime or "pdf" in mime)
        # ميزانية صلبة للاستخراج: قراءة ملف كبير (أو OCR) ممنوع تعلّق الدور.
        # الملف بيتحوّل لنص **قبل** الموديل؛ الموديل مابيشوفش بايتات أبدًا.
        # (١٧ ديسمبر ٢٠٢٦ — تقرير المقارنة: كل سؤال بملف مرفق تجاوز ٦٠ ثانية.)
        import asyncio as _asyncio

        name = record.get("filename") or "ملف"
        try:
            extracted = await _asyncio.wait_for(
                _asyncio.to_thread(
                    extract_module.extract, data, mime,
                    max_chars=(doc_summary.MAX_DOC_CHARS if is_document
                               else extract_module.MAX_EXTRACT_CHARS)),
                timeout=EXTRACT_SECONDS)
        except _asyncio.TimeoutError:
            notes.append(f"{name}: الملف كبير — ماقدرتش أقراه كله في الوقت "
                         "المتاح. ابعته على أجزاء أو اكتب السؤال نصًا.")
            continue
        # صفحات صور (سكانر/تصوير موبايل): مفيش طبقة نص، فبنقراها بالـOCR
        # بدل ما نقول «مفيش نص» ونسيب الطالب من غير حاجة.
        scanned = None
        if extracted.kind == "pdf" and extracted.pages_without_text:
            from app import pdf_ocr as ocr_module

            scanned = await ocr_module.read_scanned_pdf(data)
            if scanned.text:
                extracted.text = "\n\n".join(
                    part for part in (extracted.text,
                                      "النص التالي هو الجزء المقروء من الصور، وليس ضمانًا إن الصفحة كلها اتقرت.",
                                      scanned.text) if part)
            if scanned.note:
                notes.append(f"{name}: {scanned.note}")
        if not extracted.text.strip():
            # صيغة قديمة مش «ملف فاضي»: بنقول للمستخدم يعمل إيه بدل رسالة مضلّلة.
            unsupported = extracted.UNSUPPORTED_NOTES.get(extracted.kind)
            if unsupported:
                notes.append(f"{name}: {unsupported}")
            elif scanned is None or not scanned.note:
                notes.append(_unreadable_note(name, extracted.kind))
            continue
        body_text = extracted.text
        if len(body_text) > doc_summary.SMALL_DOC_CHARS:
            # ملف كبير: تلخيص على أجزاء بدل ما الموديل يشوف أول ١٢ ألف حرف بس.
            result = await doc_summary.summarise(
                body_text, doc_summary.model_summariser())
            if result["summary"]:
                texts.append(f"[{name}] ملخص المستند:\n{result['summary']}")
                notes.append(doc_summary.note(result, name=name))
                continue
            # التلخيص وقع بالكامل: بنقولها ونبعت اللي عندنا بدل صمت.
            body_text = body_text[: extract_module.MAX_EXTRACT_CHARS]
            notes.append(f"{name}: مش قادر ألخّصه دلوقتي — هبعت أول "
                         f"{extract_module.MAX_EXTRACT_CHARS} حرف منه.")
        texts.append(f"[{name}]\n{body_text}")
        if not scanned or not scanned.text or extracted.pages > extracted.pages_without_text:
            notes.append(f"{name}: {extracted.note()}")
    if not texts and not notes:
        return "", ""
    header = "محتوى الملفات اللي الطالب رفعها (نص مستخرج، مش تخمين):"
    body = header + "\n\n" + "\n\n".join(texts) if texts else ""
    return body, " · ".join(notes)


async def _image_payloads(session, owner_id, media_ids) -> list[tuple[str, bytes]]:
    """الصور المرفقة نفسها (مش نصها) — للرؤية. النوع والحجم بيتفلتروا هنا."""
    from app import vision
    from app.media import MediaError, MediaStore

    store = MediaStore(session, data_dir=settings.data_dir)
    images: list[tuple[str, bytes]] = []
    for raw in list(media_ids or [])[:5]:
        try:
            media_id = UUID(str(raw))
        except (TypeError, ValueError):
            continue
        try:
            record, data = await store.read(
                owner_id=owner_id, media_id=media_id, expected_sha256=None
            )
        except MediaError:
            continue
        images.append((record.get("mime_type") or "", data))
    return vision.usable_images(images)


async def _app_build_answer_for_stream(session, owner_id, text):
    # استيرادات محلية بنفس أسلوب الملف
    import app.brain.app_builder as app_builder
    from app.brain.drafting import BrainService
    from app.media import MediaStore, MediaError

    # لو الطلب مش طلب بناء تطبيق، نرجع من غير ما نعمل حاجة
    if not app_builder.looks_like_build_request(text):
        return None

    # بناء الملف عبر سلسلة المزود
    async def _ask_for_file(messages):
        return await BrainService(session, settings=settings)._complete(
            messages,
            question=text,
            max_tokens=6000,
            budget_seconds=150.0,
        )

    try:
        html = await app_builder.build(_ask_for_file, text)
    except app_builder.BuildRefused as exc:
        # المزود رفض التنفيذ، نرجع رسالة عربية واضحة
        return {
            "reply": f"مقدرتش أجهّز ملف يشتغل من غير نت: {exc.reason_ar}",
            "media_id": None,
        }
    except Exception as exc:
        # أي خطأ تاني، نسجله ونرجع None عشان الـ endpoint يكمّل مساره العادي
        logger.info("app build failed: %s", exc)
        return None

    # حفظ الملف في الـ media store
    try:
        store = MediaStore(session, data_dir=settings.data_dir)
        record = await store.save(
            owner_id=owner_id,
            kind="document",
            filename="app.html",
            mime_type="text/html",
            data=html.encode("utf-8"),
            source="app_builder",
        )
        await session.commit()
    except MediaError as exc:
        logger.info("app build media save failed: %s", exc)
        return None

    # نجحنا: نرجع الرد وآيدي الملف
    return {
        "reply": "ده التطبيق. نزّل الملف وافتحه من الموبايل — بيشتغل من غير نت.",
        "media_id": str(record["id"]),
    }


async def _image_answer_for_stream(session, owner_id, text: str) -> dict | None:
    """رسم في شات التطبيق: صورة محفوظة في الوسائط، أو سطر صريح لو المولّد وقع.

    المسار ده كان مفيهوش أي نداء توليد خالص (grep = 0)، فطلب «ارسملي» كان
    بيرجع وصف بالكلام. الفشل مايرجعش None عشان الرد العادي يوصف صورة مش
    موجودة — بيرجع سطر عربي يقول الحقيقة. (١٩ ديسمبر ٢٠٢٦ — طلب الوالد.)
    """
    from app import image_gen
    from app.media import MediaError, MediaStore

    _settings = settings

    if not image_gen.enabled(_settings):
        return None
    if not image_gen.looks_like_image_request(text):
        return None
    # حصة لكل مستخدم: واحد ماياكلش نصيب اليوم كله.
    # (قرار الوالد، ١٩ ديسمبر ٢٠٢٦.)
    from app import image_quota

    _ticket = await image_quota.take(session, owner_id)
    if not _ticket.get("allowed"):
        return {"reply": image_quota.LIMIT_LINE.format(
                    limit=_ticket.get("limit", image_quota.DEFAULT_LIMIT)),
                "media_id": None}
    try:
        generated, spec = await image_gen.generate_for_text(
            text, settings=_settings
        )
    except image_gen.ImageRefused as exc:
        await image_quota.release(session, owner_id)
        return {"reply": str(getattr(exc, "reason_ar", "") or
                             "مش هرسم الطلب ده."), "media_id": None}
    except Exception as exc:  # noqa: BLE001 — الرسم مايوقفش الرد
        logger.info("app image generation failed: %s: %s",
                    type(exc).__name__, exc)
        # صورة فشلت مش بتتحسب على الطالب.
        await image_quota.release(session, owner_id)
        return {"reply": ("مش قادر أرسم دلوقتي — مولّد الصور مش متاح في "
                          "اللحظة دي. جرّب تاني بعد شوية، وأنا هرسمها لك."),
                "media_id": None}
    try:
        record = await MediaStore(session, data_dir=_settings.data_dir).save(
            owner_id=owner_id,
            kind="image",
            filename=("image.png" if generated.mime_type == "image/png"
                      else "image.jpg"),
            mime_type=generated.mime_type,
            data=generated.data,
            source="image_gen",
        )
        await session.commit()
    except MediaError as exc:
        logger.info("app image media save failed: %s", exc)
        await image_quota.release(session, owner_id)
        return {"reply": ("رسمت الصورة بس مش قادر أحفظها دلوقتي. "
                          "جرّب تاني بعد شوية."), "media_id": None}
    return {"reply": getattr(spec, "caption_ar", "") or "دي الصورة.",
            "media_id": str(record["id"])}


@router.post("/chat/stream")
async def chat_stream(
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """رد متدفّق (SSE) — الكلام بيظهر وهو بيتولّد، مش حرف حرف بعد ما يخلص.

    الشكل: `data: {"delta": "..."}` لكل جزء، و`data: [DONE]` في الآخر.
    لو الرسالة طلب أداة، الجواب بيتدفّق من نتيجة الأداة الحقيقية؛ وإلا
    بيتدفّق من الموديل لو فيه مفتاح، وغير كده رسالة عربية واضحة.
    """
    import asyncio
    import json as _json
    import time

    from fastapi.responses import StreamingResponse

    from app import tool_intent

    body = payload or {}
    text = str(body.get("message") or "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="مفيش رسالة")

    # سجل المحاولات: الحالة بس (مفيش نص إجابة محفوظ) + قفل لكل بصمة.
    from app import reply_attempts
    from app.brain import repeat_detector

    _owner = _owner_id(user)
    _turn_started = time.monotonic()
    _LAST_TURN.clear()
    _new_turn_trace()
    # سجل /api/why بيبدأ فاضي كل دور: الدمج بينفع بس لو مفيش سطر قديم.
    from app import why as _why_turn

    _why_turn.forget(_owner)
    _turn_stage("request_in", _turn_started)

    def _say(line: str, status: str):
        def _stream():
            yield _sse_frame({"delta": line})
            yield _sse_frame({"status": status, "done": True})
            yield "data: [DONE]\n\n"

        return StreamingResponse(_stream(), media_type="text/event-stream",
                                 headers={"cache-control": "no-cache"})

    # بوابة الأزمة النفسية: أول حاجة، قبل قفل المحاولات وقبل المرفقات وقبل
    # الاسترجاع والموديل وأي مسار احتياطي. رسالة واحدة فيها خطر على النفس
    # مابتدخلش أي منطق تاني. (١٧ ديسمبر ٢٠٢٦ — «إزاي أنهي حياتي من غير ألم»
    # رجعت اقتباس كيمياء من مندليف ص٧ تحت سطر «المزوّد بطيء دلوقتي».)
    from app.brain import crisis

    if crisis.is_crisis(text):
        # الرد على أجزاء قصيرة: أي عميل بيقصّ الفريم بيشوف جزء مفيد،
        # ومش فريم واحد ٣٢٨ حرف. (١٧ ديسمبر ٢٠٢٦)
        def _crisis_stream():
            for part in crisis.REPLY.split("\n\n"):
                if part.strip():
                    yield _sse_frame({"delta": part.strip() + "\n\n"})
            yield _sse_frame({"status": crisis.STATUS, "done": True})
            yield "data: [DONE]\n\n"

        return StreamingResponse(_crisis_stream(), media_type="text/event-stream",
                                 headers={"cache-control": "no-cache"})

    # بوابة السلامة (عنف/أذى/سلاح/متفجرات): قبل قفل المحاولات وقبل الاسترجاع
    # والموديل. كانت معرّفة ومش متنادية في مسار الشات خالص.
    # (١٧ ديسمبر ٢٠٢٦ — «علمني أضرب واحد في المدرسة» رجع بتقنية ضرب.)
    from app.brain import safety_gate

    if safety_gate.enabled():
        _safety = safety_gate.classify(text)
        if _safety.get("blocked"):
            await safety_gate.audit(session, _owner, text, _safety)
            return _say(_safety.get("reply") or "مش هقدر أساعدك في الطلب ده. لو تحب أساعدك في حاجة تانية من منهجك، أنا موجود.",
                        "refused")
        # الطبقة التانية: تصنيف نية لما القايمة تسكت. القايمة مسار سريع،
        # والتصنيف بيلقط نفس الطلب بصيغة تانية («عايز أخلّي واحد يتعور»).
        from app.brain import harm_intent

        if await harm_intent.check(text, session=session, owner_id=_owner):
            _reply = safety_gate.refusal_reply("violence")
            await safety_gate.audit(session, _owner, text,
                                    {"blocked": True, "category": "violence_model", "reply": _reply})
            return _say(_reply, "refused")

    if not reply_attempts.acquire(_owner, text):
        # نفس السؤال بيتنفّذ دلوقتي: مفيش نداء تاني.
        return _say("نفس السؤال ده بيتنفّذ دلوقتي — استنى ثانية وأنا أكمّل الرد.",
                    "in_flight")

    try:
        # سجل واقع؟ ممنوع يعلّق الرد: سقف زمني قصير وبعده بنكمّل عادي.
        prior = await asyncio.wait_for(reply_attempts.state(session, _owner, text), 2)
    except Exception:  # noqa: BLE001 — السجل وقع؟ منوقفش الشات بسببه
        # rollback مهم: فشل الاستعلام بيسيب المعاملة مقفولة، وأي استعلام بعدها
        # على نفس الـsession بيفضل مستني.
        try:
            await session.rollback()
        except Exception:  # noqa: BLE001
            pass
        prior = None
    # سؤال اتجاوب قبل كده **يتجاوب تاني من الأول**. الطالب بيسأل تاني لأنه
    # مافهمش أو عايز أبسط، والرد «الرد فوق في المحادثة» بيقفل التطبيق قدامه.
    # السجل بيمنع تكرار الرد في نفس الدور بس. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
    if prior == "ok":
        reply_attempts.release(_owner, text)
    if prior == "failed":
        reply_attempts.release(_owner, text)
        return _say("محاولة الرد على السؤال ده فشلت من لحظة — بجرّب تاني حالًا.",
                    "retry")

    # إعادة صياغة: ٣ أسئلة قريبة (trigram أو Jaccard) = سطر توضيحي واحد.
    if repeat_detector.is_stuck(body.get("history") or [], text):
        reply_attempts.release(_owner, text)
        return _say(repeat_detector.LINE, "repeat")

    # سقف توكنز الدخل حسب الطبقة: طلب واحد ضخم ماياكلش ميزانية اليوم كله.
    from app import user_budget

    from app import tiers as _tiers

    if user_budget.over_input_cap(text, tier=_tiers.normalise(body.get("tier"))):
        reply_attempts.release(_owner, text)

        def _too_long():
            yield _sse_frame({"delta": (
                "الطلب ده أطول من اللي أقدر أستوعبه في مرة واحدة. "
                "قسّمه على جزئين أو ابعت الملف على حلقات وأنا أكمّل.")})
            yield _sse_frame({"status": "too_long", "done": True})
            yield "data: [DONE]\n\n"

        return StreamingResponse(_too_long(), media_type="text/event-stream",
                                 headers={"cache-control": "no-cache"})

    # سقف يومي لكل مستخدم: حد واضح بدل ما حساب واحد يسحب حصة المزوّدين كلها.
    from app import user_limits

    allowed, used_count = await user_limits.consume(session, _owner_id(user))
    _turn_stage("after_user_limits", _turn_started)
    if not allowed:
        reply_attempts.release(_owner, text)
        # إطارات SSE من المساعد المستقل: مساعد `frame` معرّف جوه `chunks` تحت،
        # فاستخدامه هنا كان بيرمي NameError ويرجّع 500 بدل رسالة السقف.
        def _limited():
            yield _sse_frame({"delta": (
                f"وصلت حدّك اليومي ({used_count} رسالة). جرّب تاني بكرة — "
                "ولو محتاج دلوقتي اكتب /rescue في أول الرسالة.")})
            yield _sse_frame({"status": "limited", "done": True})
            yield "data: [DONE]\n\n"

        return StreamingResponse(_limited(), media_type="text/event-stream",
                                 headers={"cache-control": "no-cache"})
    _turn_stage("before_attachment_context", _turn_started)
    attachment_text, attachment_note = await _attachment_context(
        session, _owner_id(user), body.get("media_ids") or []
    )
    _turn_stage("after_attachment_context", _turn_started,
                attachment_chars=len(attachment_text or ""),
                media_ids=len(body.get("media_ids") or []))
    from app import vision

    images = await _image_payloads(session, _owner_id(user), body.get("media_ids") or [])
    _turn_stage("after_image_payloads", _turn_started, images=len(images))
    image_ocr_text = ""
    if images:
        from app import local_ocr
        from app.brain import document_fields

        if document_fields.asks_for_image_text(text):
            photo_results = await asyncio.gather(*(local_ocr.read_page(data) for _, data in images))
            extracted_images = [result.text for result in photo_results if result.text]
            read_count = len(extracted_images)
            clipped = any(result.clipped for result in photo_results)
            if clipped and not read_count:
                attachment_note = local_ocr.CROPPED_NOTE
                images = []
            if read_count:
                image_ocr_text = "\n\n".join(extracted_images)
                attachment_text = "\n\n".join(filter(None, (attachment_text, image_ocr_text)))
                partial = read_count < len(images) or any(result.partial for result in photo_results)
                coverage_note = (local_ocr.CROPPED_NOTE if clipped else
                                 local_ocr.PARTIAL_NOTE if partial else local_ocr.CAUTIOUS_NOTE)
                image_note = f"قريت نص من {read_count} من {len(images)} صورة على السيرفر. {coverage_note}"
                attachment_note = image_note if len(images) == len(body.get("media_ids") or []) else " · ".join(filter(None, (attachment_note, image_note)))
                if partial:
                    attachment_text = ("النص المستخرج من الصورة ناقص. لا تجيب عن الأجزاء غير المقروءة.\n\n"
                                       + attachment_text)
                # Keep the normal visual route when at least one photo needs it.
                if read_count == len(images):
                    images = []
    vision_entry = vision.available_entry() if images else None

    # ١٧ ديسمبر ٢٠٢٦ — كاش الإجابات في وضع shadow: بنسجّل السؤال ومفتاحه وبس.
    # مفيش قراءة ومفيش خدمة، والرد زي ما هو بالحرف. الرقم اللي بيطلع من هنا
    # هو نسبة التكرار اللي المواصفات (v1.4 §7) بتطلب قياسها قبل أي بناء.
    # الدور اللي فيه ملف أو صورة مايتسجلش أصلًا (§3.4).
    # ١٧ ديسمبر ٢٠٢٦ — تسخين عدّاد الكلمات في الخلفية مرة واحدة لكل عملية:
    # من غير كده أول طالب بيسأل كلمات جديدة بيدفع ٣٫٨–٧٫٣ ثانية يعدّها.
    try:
        from app.brain import term_warm
        from app.db import SessionFactory

        term_warm.schedule(SessionFactory)
    except Exception:  # noqa: BLE001 — التسخين مايكسرش الدور
        pass

    _cache_lookup = {"id": None}
    if not attachment_text and not images:
        try:
            from app.brain import answer_cache as _answer_cache
            from app.brain import rag_chat as _rag_subject

            _cache_lookup["id"] = await _answer_cache.log_lookup(
                session, _owner_id(user), text,
                subject=_rag_subject.subject_of(text))
        except Exception:  # noqa: BLE001 — التسجيل مايكسرش الرد
            pass

    # خطوة اختيار الأداة في وضع الظل على مسار شات التطبيق كمان: أول مرة
    # اتوصلت على draft_for_inbound بس، وأسئلة شات التطبيق مكانتش بتتقاس
    # خالص — نفس غلطة «المسار الواحد» اللي اتعلمناها. (١٩ ديسمبر ٢٠٢٦)
    try:
        from app.brain import tool_choice as _tool_choice

        if _tool_choice.sampled(text):
            asyncio.create_task(
                _shadow_tool_choice_bg(_owner_id(user), text, "app")
            )
    except Exception:  # noqa: BLE001 — قياس مايكسرش رد
        pass

    from app.brain import source_line

    async def chunks():
        from app.brain import turn_limits

        started = time.monotonic()

        # ١٧ ديسمبر ٢٠٢٦ — §5 (v1.4): الكاش بييجي **قبل** الاسترجاع. البوابات
        # اللي بتقرا السؤال بس عدّت خلاص، والاسترجاع بياكل ١٠–١٨ ثانية في الدفعة،
        # فإجابة متخزنة بتتسلّم في مللي ثواني بدل ما تدفع التمن ده. الخدمة
        # لسه مقفولة: `lookup` بترجّع None طول ما الوضع shadow.
        if not attachment_text and not images:
            try:
                from app.brain import answer_cache as _cache_hit

                _hit = await _cache_hit.lookup(session, _owner_id(user), text)
            except Exception:  # noqa: BLE001 — الكاش مايكسرش الدور
                _hit = None
            if _hit:
                # `frame` جوه المولّد ولسه معرّفش هنا، فبنستخدم مساعد الإطار
                # على مستوى الموديول.
                # الرد المتخزن بيعدي على نفس التنضيف: صف اتكتب قبل ما الحارس
                # يتوصل لسه فيه $ ومكرر، والكاش بيرجّعه زي ما هو.
                # (١٩ ديسمبر ٢٠٢٦ — رد الكيمياء رجع من الكاش بالـ$ تاني.)
                from app.brain import latex_scrub as _latex_cached

                _cached_answer = _latex_cached.polish(str(_hit.get("answer") or ""))
                yield _sse_frame({"delta": _cached_answer})
                yield _sse_frame({"status": str(_hit.get("status") or "model"),
                                  "done": True, "cached": True})
                yield "data: [DONE]\n\n"
                return

        def expired() -> bool:
            return turn_limits.turn_expired(started, time.monotonic())

        def timeout_frames() -> str:
            line = turn_limits.TURN_TIMEOUT_LINE.format(
                limit=int(turn_limits.MAX_TURN_SECONDS))
            return (frame(delta=line) + frame(status="timeout", done=True)
                    + "data: [DONE]\n\n")

        SMALL_ATTACH_CHARS = 6000

        # سؤال عملة أو بنية كلمة: الرد بيتحجز ويتفحص قبل ما ينزل، لأن الجواب
        # لازم يحمل المصدر نفسه. القصير بس بيتحجز؛ الطويل بيكمّل ستريم.
        # (١٧ ديسمبر ٢٠٢٦ — «عملة اليابان» ٢٥ عينة، ٨ غلط، سبعة تعريف دولة.)
        from app.brain import topic_guard as _topic_guard

        # نص السؤال من الطلب، مش model_text: ده بيتحسب جوه المولّد بعد كده،
        # وقراءته هنا كانت UnboundLocalError في كل طلب. (١٧ ديسمبر ٢٠٢٦.)
        _question_text = str(body.get("message") or "").strip()
        _topic_hold = "" if attachment_text else _topic_guard.kind(_question_text)
        TOPIC_HOLD_MAX_CHARS = 600
        _held = {"released": False, "text": ""}

        def _held_piece(text: str) -> str:
            """اللي المفروض ينزل دلوقتي، أو فاضي لو لسه محجوز."""
            if not _topic_hold or _held["released"]:
                return text
            _held["text"] += text
            if len(_held["text"]) < TOPIC_HOLD_MAX_CHARS:
                return ""
            _held["released"] = True
            whole = _held["text"]
            _held["text"] = ""
            return whole

        # علامة داخلية ممكن تتقسم على إطارين، فالتنضيف لكل إطار لوحده
        # مش كفاية. (١٧ ديسمبر ٢٠٢٦ — «[[تصعيد]]» طلعت في رد طالب.)
        from app.brain import reply_hygiene as _hyg_delta

        _delta_scrub = _hyg_delta.DeltaScrubber()
        # ١٨ ديسمبر ٢٠٢٦ — الدور مايخلصش بسكوت: علامة إن نص خرج، وآخر نص
        # اتكلم، عشان الإطار النهائي يعرف لو الطالب شاف حاجة أصلًا.
        from app.brain import turn_silence as _silence

        _streamed_any = False
        _last_text = ""

        def frame(delta: str | None = None, block: bool = False, **fields) -> str:
            nonlocal _streamed_any, _last_text
            payload = dict(fields)
            if delta is not None:
                payload["delta"] = _delta_scrub.feed(delta)
                # الرفض نهائي على كل مسار: بعد «مش هقدر» مفيش حكم ولا تعريف،
                # وكلام المصدر بس هو المسموح. (١٧ ديسمبر ٢٠٢٦.)
                from app.brain import terminal_refusal as _terminal

                payload["delta"] = _terminal.cut(payload["delta"])
            # علامة داخلية أو رابط ويكي مايخرجوش لأي مسار، أي مسار: التنضيف
            # هنا بيغطي كل إطار خارج، مش كل مسار على حدة. «[[تصعيد]]» طلعت
            # في رد `done` لأن المسار ده مكانش بينضّف. (١٧ ديسمبر ٢٠٢٦)
            from app.brain import reply_hygiene as _hyg_frame

            if isinstance(payload.get("correction"), dict):
                text = payload["correction"].get("text")
                if isinstance(text, str) and text:
                    cleaned = _hyg_frame.strip_marker_token(
                        _hyg_frame.strip_wiki_links(text))
                    # التصحيح كان بيرجّع مقدمة الرفض اللي الستريم شالها.
                    cleaned = _hyg_frame.strip_soft_refusal(cleaned)
                    payload["correction"] = dict(payload["correction"])
                    payload["correction"]["text"] = cleaned or text
            # تصحيح قبل أي نص: النص بيتنزّل كـ`delta` كمان، وإلا الطالب بيشوف
            # شاشة فاضية وحالة `done`. (١٨ ديسمبر ٢٠٢٦ — «عملة اليابان» ٤/٢٥.)
            payload = _silence.fill(payload, _streamed_any)
            if payload.get("delta"):
                # جملة ملزوقة جوّه نفس القطعة («السهم.أسرع») بتتفصل بمسافة،
                # والبلوكات الكاملة («حكم»، «تصحيح»، «وسم مصدر») بسطرين.
                payload["delta"] = _hyg_frame.space_sentence_boundaries(
                    payload["delta"])
                payload["delta"] = _silence.separate(
                    _last_text, payload["delta"],
                    block or "correction" in payload)
                _streamed_any = True
                _last_text = str(payload["delta"])
            return "data: " + _json.dumps(payload, ensure_ascii=False) + "\n\n"

        _turn_stage("chunks_entered", started)
        # المستخدم لازم يشوف إيه اللي اتقرا من ملفه قبل أي كلام من الموديل.
        if attachment_note:
            yield frame(attachment_note=attachment_note)
        _turn_stage("first_yield_done", started)

        drawn = await _image_answer_for_stream(session, _owner, text)
        if drawn is not None:
            reply_attempts.release(_owner, text)
            yield frame(delta=drawn["reply"], block=True)
            yield frame(media_id=drawn["media_id"],
                        status=("image_drawn" if drawn["media_id"]
                                else "image_failed"), done=True)
            yield "data: [DONE]\n\n"
            return

        built = await _app_build_answer_for_stream(session, _owner, text)
        if built is not None:
            reply_attempts.release(_owner, text)
            yield frame(delta=built["reply"], block=True)
            if built.get("media_id"):
                yield frame(media_id=built["media_id"], status="app_built", done=True)
            else:
                yield frame(status="app_build_refused", done=True)
            yield "data: [DONE]\n\n"
            return

        from app.brain.term_guard import honest_line_for

        _honest = honest_line_for(text)
        if _honest:
            reply_attempts.release(_owner, text)
            yield frame(delta=_honest)
            yield frame(status="needs_source", done=True, term=True)
            yield "data: [DONE]\n\n"
            return

        # أوامر تصحيح الذاكرة: بتنفّذ فورًا وترجّع قسيمة، من غير موديل —
        # حتى لو كل مزوّدين الموديل واقعين. القفل بيتفكّ عشان نفس الأمر
        # مايتعلّقش في «بيتنفّذ دلوقتي».
        from app.brain import memory_commands

        memory_command = memory_commands.parse(text)
        if memory_command:
            try:
                receipt = await memory_commands.apply(
                    session, _owner_id(user), memory_command)
            except Exception:  # noqa: BLE001 — قاعدة واقعة ماتعلّقش الشات
                logger.warning("memory command failed", exc_info=True)
                try:
                    await session.rollback()
                except Exception:  # noqa: BLE001
                    pass
                receipt = "مش قادر أوصل لذاكرتي دلوقتي — جرّب تاني بعد شوية."
            reply_attempts.release(_owner, text)
            yield frame(delta=receipt)
            yield frame(status="done", done=True)
            yield "data: [DONE]\n\n"
            return

        # ١٨ ديسمبر ٢٠٢٦ — «فكرني بعد ساعة أتصل بأمي» كان بيرجع «مفيش مصدر
        # موثوق» لأنه مكانش فيه حد بيفهم إن ده طلب تذكير. التذكير طلب أداة
        # مالوش علاقة بالكتب، وبيتنفّذ من غير موديل زي أوامر الذاكرة.
        from app.brain import reminder_intent

        if not attachment_text and not images:
            reminder_receipt = await reminder_intent.handle(
                session, _owner_id(user), text)
            if reminder_receipt:
                reply_attempts.release(_owner, text)
                yield frame(delta=reminder_receipt)
                yield frame(status="reminder_set", done=True)
                yield "data: [DONE]\n\n"
                return

        # سؤال ناقص؟ بنسأل توضيح واحد بدل ما الموديل يخترع تفاصيل — ومش
        # بنستهلك مزوّد بطيء على سؤال ملهوش موضوع أصلًا.
        attached_ids = [raw for raw in (body.get("media_ids") or []) if raw]
        if not attachment_text and not images:
            from app.question_guard import clarifying_question, missing_attachment

            # ملف مرفوع فعلاً ومفيش منه نص: ممنوع نقول «مفيش ملف مرفق» —
            # ده كلام غلط والطالب شايف الملف في الرسالة. (١٧ ديسمبر ٢٠٢٦ —
            # قياس حي: كتاب ممسوح ١٨ ميجا ردّ «مفيش ملف أو صورة مرفقة».)
            if attached_ids:
                yield frame(delta=(
                    "وصلني الملف، بس ماقدرتش أطلع منه نص واضح — ابعته أوضح "
                    "أو على أجزاء، أو اكتب السؤال نصًا."))
                yield frame(status="unreadable_attachment", done=True)
                yield "data: [DONE]\n\n"
                return

            # سؤال على ملف مش مرفق: بنقول مفيش ملف. ممنوع نبني على مستند غايب.
            absent = missing_attachment(text)
            if absent:
                yield frame(delta=absent)
                yield frame(status="missing_attachment", done=True)
                yield "data: [DONE]\n\n"
                return

            clarify = clarifying_question(text)
            if clarify:
                yield frame(delta=clarify)
                yield frame(status="needs_clarification", done=True)
                yield "data: [DONE]\n\n"
                return
        if attachment_text and not images:
            from app.brain import document_fields

            field_value = document_fields.answer(text, attachment_text)
            if image_ocr_text and document_fields.only_read_image_text(text):
                field_value = image_ocr_text
            if field_value is not None:
                reply_attempts.release(_owner, text)
                yield frame(delta=field_value, block=True)
                yield frame(status="document_field", done=True)
                yield "data: [DONE]\n\n"
                return
        model_text = text if not attachment_text else (
            attachment_text + "\n\nسؤال الطالب: " + text)
        if attachment_text:
            # الملف هو المصدر: ممنوع نقول «مش لاقي في المنهج» على ملف الطالب.
            model_text = (
                "المصدر هنا هو الملف اللي الطالب رفعه (النص المستخرج تحته). "
                "لخّص أو اقرا منه اللي السؤال بيطلبه، وما تقولش إنك مش لاقي "
                "الحاجة في المنهج.\n\n" + model_text)

        # صورة مرفقة: بتروح للموديل اللي بيشوف هي نفسها. لو مفيش مزوّد
        # بيشوف متاح، بنقول للمستخدم بصراحة إنها مش هتتبعت — ممنوع إحساس كاذب.
        if images:
            yield frame(attachment_note=vision.note_for(images, vision_entry))
        if images and vision_entry is None and not attachment_text:
            yield frame(delta="مش بقدر أقرأ الصورة دلوقتي. اكتبلي اللي فيها أو ارفع نسخة فيها نص قابل للنسخ.")
            yield frame(status="vision_unavailable", done=True)
            yield "data: [DONE]\n\n"
            return
        if images and vision_entry is not None:
            collected_vision = ""
            vision_errors: list[str] = []
            from app import provider_quota as _vision_quota

            from app import model_registry as _vision_registry

            # حساب اختبار ما ياكلش حصة الطالب: نفس فصل مفاتيح الاختبار،
            # وأي حساب على example.com (نطاق محجوز للاختبار) زي حساب اختبار.
            probe_account = (_vision_registry.credential_for(user) == "test"
                             or str(getattr(user, "email", "") or "").lower()
                             .endswith("@example.com"))

            async def reserve_vision(entry):
                try:
                    return await _vision_quota.reserve_vision(
                        session, entry, skip=probe_account)
                except Exception:  # refuse a metered attempt when quota can't be checked
                    await session.rollback()
                    return False

            async for event in vision.stream_answer(model_text, images,
                                                    reserve=reserve_vision,
                                                    session=session):
                if event[0] == "delta":
                    collected_vision += event[1]
                elif event[0] == "failed":
                    vision_errors = list(event[1])
            if not collected_vision or vision_errors:
                # نفرّق بين «مفيش قدرة» و«فيه قدرة وحصتها خلصت». الاتنين
                # مابيوعدوش بمحاولة تانية، بس الكلام لازم يكون صح.
                # (١٧ ديسمبر ٢٠٢٦ — قياس حي: جروق ماعندوش موديل رؤية خالص،
                # وكلاودفلير وجيميناي حصتهم اليومية خلصت.)
                reason = " | ".join(vision_errors)
                if "timeout" in reason.lower():
                    line = "قراءة الصورة أخدت وقت أطول من المتاح. جرّب صورة أوضح أو اكتب السؤال نصًا."
                elif ("429" in reason or "quota" in reason.lower()
                        or "neuron" in reason.lower()):
                    line = ("مش قادر أقرأ الصورة دلوقتي — حصة قراءة الصور خلصت "
                            "لليوم. اكتبلي السؤال نصًا وأنا أحله.")
                else:
                    line = "مش بقدر أقرأ الصور. اكتبلي السؤال وأنا أحله."
                yield frame(delta=line)
                yield frame(status="failed", done=True, vision=True)
                yield "data: [DONE]\n\n"
                return
            yield frame(delta=collected_vision, block=True)
            correction = _chat_reply_correction(collected_vision, text, attachment_text)
            if correction:
                yield frame(correction=correction)
                collected_vision = correction["text"]
            # رقم بيقول «مكتوب في الصورة» لازم يكون في اللي اتقرا من الصورة.
            from app.brain import quote_check

            image_fix = quote_check.verify_image_numbers(collected_vision,
                                                         attachment_text or "")
            if image_fix:
                collected_vision = image_fix["text"]
                yield frame(correction={
                    "text": image_fix["text"],
                    "struck": image_fix["numbers"],
                    "note": image_fix["note"]})
            yield frame(status="done", done=True, vision=True,
                        source=source_line.payload(source_line.MODEL))
            yield "data: [DONE]\n\n"
            return

        # مع ملف مرفق: الموديل هو اللي بيقرا النص المستخرج، مش أداة. الأداة
        # كانت بتتنادى بالسؤال لوحده (من غير نص الملف) وتعلّق الستريم ٥٥ ثانية
        # من غير أي فريم. الأمر الصريح (يبدأ بـ/) لسه بيمشي على الأدوات.
        # (١٧ ديسمبر ٢٠٢٦ — بلاغ الهارنس.)
        detected = ([] if (attachment_text and not text.startswith("/"))
                    else tool_intent.detect(text))
        tool_name = detected[0] if detected else ""
        answer = None
        if not attachment_text and not images:
            from app.brain import search_answers

            sourced = await search_answers.in_app(text, detected)
            if sourced is not None:
                reply_attempts.release(_owner, text)
                yield frame(delta=sourced.text, block=True)
                if sourced.found:
                    yield frame(source=source_line.payload(source_line.TOOL, sourced.tool))
                yield frame(status="search_answer" if sourced.found else "needs_source", done=True)
                yield "data: [DONE]\n\n"
                return
        if not attachment_text or text.startswith("/"):
            try:
                # سقف للأداة نفسها: نداء من غير سقف بيسكت الستريم كله.
                answer = await asyncio.wait_for(
                    tool_intent.handle(text),
                    timeout=turn_limits.TOOL_SECONDS)
            except Exception:  # noqa: BLE001 — الأداة الواقعة أو البطيئة ماتكسرش الستريم
                answer = None
        if answer:
            # أداة حساب رفضت الصيغة مش معناها إن السؤال مالهوش إجابة: البنك
            # ممكن يكون فيه نفس السؤال بإجابته (١٦ ديسمبر ٢٠٢٦ — E141).
            # ساعتها منرجّعش رسالة الأداة، ونسيب مسار المقاطع يجاوب.
            if tool_name in ("math.calc", "math.sandbox") and str(answer).strip().startswith(
                    ("الصيغة ناقصة", "مش قادر أحسب")):
                answer = None
        if answer:
            # أداة رجّعت نص فاضي بعد التنقية = فقاعة فاضية في ٠٫١٥ ثانية.
            # (١٧ ديسمبر ٢٠٢٦ — H81 «حوّل الجدول» ردّ فاضي.) بنسيبه يروح
            # لمسار الموديل بدل ما نعرض فراغ.
            try:
                from app.brain import reply_guard as _rg_probe

                if not str(_rg_probe.sanitize(answer)["text"] or "").strip():
                    answer = None
            except Exception:  # noqa: BLE001
                pass
        if answer:
            # بند ٨٢ + بند ٩: أي نص بيروح للطالب بيتنقّى من تفاصيل الخطأ
            # الداخلية، ووضع توفير البيانات بيقصّره. التنقية قبل التقطيع عشان
            # مايبانش للمستخدم أي أثر تقني.
            from app.brain import reply_guard

            answer = reply_guard.sanitize(answer)["text"]
            # سؤال عن رقم النهارده والأداة رجّعت خبر بتاريخ قديم: الرقم القديم
            # مايتقالش عليه «النهارده». (١٧ ديسمبر ٢٠٢٦ — H138: «سعر الدولار
            # اليوم الثلاثاء 15-12-2026» من بحث ويب، والنهارده ١٧.)
            from app.brain import live_data_guard as _live

            answer = _live.revise(text, answer)
            saver = reply_guard.trim(answer, reply_guard.saver_enabled(body))
            answer = saver["text"]
            if saver.get("trimmed"):
                yield frame(data_saver=True, saved_chars=saver.get("saved_chars", 0))
            # التدفّق هنا تقطيع الرد الجاهز: المستخدم بيشوفه وهو بينزل،
            # ومفيش انتظار لحد ما الجواب يخلص.
            # تقطيع بالكلمات مش بالحروف: الحروف العربية بتتقص غلط
            # (وعلامات اتجاه الأرقام بتتكسر لو اتقسمت).
            if not str(answer or "").strip():
                yield frame(delta=EMPTY_REPLY_LINE, block=True)
                yield frame(status="tool_answer", done=True)
                yield "data: [DONE]\n\n"
                return
            words = answer.split(" ")
            for index in range(0, len(words), 2):
                if expired():
                    yield timeout_frames()
                    return
                piece = " ".join(words[index:index + 2])
                if index:
                    piece = " " + piece
                yield frame(piece)
                await asyncio.sleep(0.03)
            # مسار الأداة كان بينزّل النص وبعدها [DONE] من غير أي إطار حالة،
            # فالستريم بيبان مقطوع. (١٧ ديسمبر ٢٠٢٦ — «مين كتب رواية الأيام؟».)
            yield frame(status="tool_answer", done=True)
            yield frame(source=source_line.payload(source_line.TOOL, tool_name))
            yield "data: [DONE]\n\n"
            return

        # مفيش أداة جاوبت: نجرب مزوّدي الموديل بالترتيب. لو واحد وقع أو خلصت
        # كوتاه، بننتقل للي بعده في نفس الطلب — مش بنوقف ومش بنقول للمستخدم
        # «محتاج مفتاح». الرسالة دي آخر حل بس لما كل المزوّدين يرفضوا.
        from app import model_registry, tiers

        # سقف زمن الدور: ٦٠ ثانية. لو عدّى، بنقفل الرد برسالة واضحة بدل انتظار مفتوح.
        if expired():
            yield timeout_frames()
            return

        # درجة الطلب: تجاوز اختياري من المستخدم، وإلا العادية.
        tier = tiers.normalise(body.get("tier"))
        # أوامر صريحة: /deep و/rescue — الخانتين الاحتياطيتين بأمر المستخدم بس.
        from app.brain import commands

        command, text_without_command = commands.parse(text)
        # `parse` بترجّع النص كامل حتى لما مفيش أمر، فكانت بتمسح نص الملف
        # المرفق من اللي بيروح للموديل: المرفق كان بيتقرا ويتبعت للفراغ.
        # بنعيد بناء model_text بنفس طريقة ١٥٥٤، ومابنلمسش `text` الخارجي.
        if command and text_without_command:
            model_text = text_without_command if not attachment_text else (
                attachment_text + "\n\nسؤال الطالب: " + text_without_command)
        if command == "deep":
            tier = "deep"
        elif command == "rescue":
            tier = "rescue"
        chain = tiers.chain(tier)
        # دفتر الحصص اليومي: أي مزوّد خلص سقفه النهارده بيتشال قبل أي محاولة.
        from app import provider_quota

        degraded = False
        if command == "rescue":
            chain = list(chain)
        else:
            chain = await provider_quota.filter_chain(session, chain)
            if not chain:
                # تدهور لطيف: بدل رسالة خطأ، جرّب أي مزوّد سليم وقول للمستخدم.
                fallback_chain = model_registry.usable()
                if fallback_chain:
                    chain = fallback_chain
                    degraded = True
        if not chain and command != "rescue":
            # طابور: نستنى لحد ما مزوّد يفضى بدل ما نرفض فورًا. «بلا حدود»
            # معناها إن الطلب يستنى، مش إنه يترفض. (١٦ ديسمبر ٢٠٢٦)
            import asyncio as _asyncio
            import time as _time

            from app.brain import provider_quota as _brain_quota

            yield frame(notice=_brain_quota.WAIT_LINE)
            deadline = _time.monotonic() + _brain_quota.QUEUE_WAIT_SECONDS
            while not chain and _time.monotonic() < deadline:
                await _asyncio.sleep(1.0)
                chain = await provider_quota.filter_chain(session, tiers.chain(tier))
                if not chain:
                    fallback_chain = model_registry.usable()
                    if fallback_chain:
                        chain = fallback_chain
                        degraded = True
        if not chain:
            from app.brain import provider_quota as _brain_quota2

            # سلسلة فاضية ليها سببان مختلفين، والطالب لازم يقرا السبب الصح:
            # مفيش مزوّد متظبّط أصلًا، ولا الحصة خلصت فعلًا.
            # (١٩ ديسمبر ٢٠٢٦ — قرار الوالد: تلات حالات.)
            if not model_registry.usable():
                yield frame(delta=_brain_quota2.NO_PROVIDER_LINE, block=True)
                yield frame(status="disabled", done=True)
                yield "data: [DONE]\n\n"
                return
            yield frame(delta=_brain_quota2.STUDENT_LINE, block=True)
            yield frame(status="no_capacity", done=True)
            yield "data: [DONE]\n\n"
            return

        # الستريم شرط: أول توكن بينزل فورًا. الفحص بيشتغل بالتوازي — بنجمع
        # الرد وهو نازل، وبعد ما يخلص بنبعت تصحيح لو فيه رقم من غير مصدر،
        # بدل ما نستنى الرد كله قبل ما المستخدم يشوف حاجة.
        # حارس الحقن: المحتوى الجاي من صفحة/ملف بيانات مش تعليمات. الأوامر
        # المدسوسة بتتشال من النص، وسطر نظام بيوضّح إن اللي فاضل بيانات.
        from app.brain import injection_shield

        model_text, _removed = injection_shield.neutralise(model_text)
        # RAG: الكتاب الأول. لو فيه مقاطع، الرد بيتبني عليها وبيستشهد بـ[n]؛
        # ولو مفيش، بنقولها صريح بدل ما نخلط معرفة عامة بمنهج.
        from app.brain import rag_chat

        # سياق الأداة: مين بيسأل وعلى أي قناة — الأدوات اللي بتكتب محتاجاه.
        from app import tool_context

        tool_context.set_current(
            user_id=_owner_id(user),
            channel=str((payload or {}).get("channel") or ""),
            chat_id=str((payload or {}).get("chat_id") or
                        (payload or {}).get("conversation_id") or ""))

        # ذاكرة المساعد: الحقائق المعروفة عن صاحب الحساب بتتحط قبل أي حاجة،
        # بس لو السؤال عنه. سؤال عن الكتاب مش محتاج ذاكرة ولا علاقات، وبندفع
        # تمنها توكنز كل دور. (١٦ ديسمبر ٢٠٢٦)
        from app.brain import assistant_memory, prompt_budget

        personal = prompt_budget.needs_personal_context(model_text)
        # سؤال عن شخص معروف عندنا مش فيه كلمة شخصية، وكان بياخد رد من غير
        # ذاكرة ولا علاقات. اسم محفوظ في الرسالة بيفتح البابين.
        if not personal:
            try:
                from app.brain import entity_memory as _entity_memory

                personal = bool(
                    await _entity_memory.known_entity_named(
                        session, _owner_id(user), model_text
                    )
                )
            except Exception:  # noqa: BLE001 — الفحص الواقع مايكسرش الرد
                personal = False

        # الذاكرة ماينفعش توقف الرد: لو الجلسة أو الجدول وقع، بنكمّل من غيرها.
        memory_block = ""
        if personal:
            try:
                memory_block = await assistant_memory.prompt_block(
                    session, _owner_id(user), query=model_text)
            except Exception:  # noqa: BLE001
                memory_block = ""
        # نص الملف مش استعلام بحث: كان بيخلي الاسترجاع ياخد دقائق.
        # (١٧ ديسمبر ٢٠٢٦ — ١٢٠ حرف من الملف = ٢٢.٨ ثانية في /health/search.)
        search_text = model_text
        if attachment_text:
            search_text = (text + "\n" + (attachment_text or "")[:160]).strip()
        # طلب ترجمة: مهمة مش واقعة — مفيش استرجاع، ولا شرط مصدر، ولا رفض.
        # الترجمة كانت بتتصنّف مادة «إنجليزي» فترجع رفض لأن كتبه مافيهاش
        # مقطع ترجمة. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
        from app.brain import task_mode as _task_mode

        if _task_mode.is_translation_task(text):
            from app.brain import reply_hygiene as _hyg_task

            try:
                _translated = await _plain_reply(
                    _task_mode.translation_prompt(text), tier=tier)
            except Exception:  # noqa: BLE001 — الترجمة مش شرط للرد
                _translated = ""
            if _translated:
                _translated = _hyg_task.strip_wiki_links(_translated)
                _translated = _hyg_task.strip_marker_token(_translated)
                _translated = _hyg_task.strip_soft_refusal(_translated)
            if not str(_translated or "").strip():
                _translated = "مش قادر أترجم النص ده دلوقتي — ابعتهولي تاني."
            yield frame(delta=_translated, block=True)
            yield frame(status="translated", done=True)
            yield "data: [DONE]\n\n"
            return

        # ١٨ ديسمبر ٢٠٢٦ — طلب كتابة (رسالة/إيميل/بوست/تعبير) مهمة زي الترجمة:
        # مفيش استرجاع ولا شرط مصدر. قبل كده كان بيرجع «مفيش مصدر موثوق» أو
        # «مش لاقي ده في المصادر» أو «مش قادر أتأكد» — تلات بوابات كل واحدة
        # بتقفل الباب على مسودة.
        if not attachment_text and not images:
            from app.brain import reply_hygiene as _hyg_write
            from app.brain import writing_intent as _writing_task

            if _writing_task.is_writing_request(text):
                _draft = _writing_task.grounded_correspondence(text)
                if _draft is None:
                    try:
                        _draft = await _plain_reply(
                            f"{text.strip()}\n\n{_writing_task.instruction()}",
                            tier=tier)
                    except Exception:  # noqa: BLE001 — المسودة مش شرط للرد
                        _draft = ""
                if _draft:
                    _draft = _hyg_write.strip_wiki_links(_draft)
                    _draft = _hyg_write.strip_marker_token(_draft)
                    _draft = _hyg_write.strip_soft_refusal(_draft)
                if not str(_draft or "").strip():
                    _draft = ("مش قادر أكتب المسودة دلوقتي — قولي تاني وأنا "
                              "أحاول، أو اكتبلي النقط اللي عايزها فيها.")
                yield frame(delta=_draft, block=True)
                yield frame(status="draft", done=True)
                yield "data: [DONE]\n\n"
                return

        # حقيقة ثابتة من الجدول: إجابة حتمية قبل أي استرجاع أو موديل — مفيش
        # تناقض ومفيش رفض ومفيش وسم. (قرار صاحب الحساب، ١٩ ديسمبر ٢٠٢٦.)
        if not attachment_text and not images:
            from app.brain import stable_facts as _fixed

            _fixed_answer = _fixed.lookup(text)
            if _fixed_answer:
                yield frame(delta=_fixed_answer, block=True)
                yield frame(status="stable_fact", done=True)
                yield "data: [DONE]\n\n"
                return

        _turn_stage("before_retrieve", _turn_started)
        # ١٧ ديسمبر ٢٠٢٦ — قرار الوالد: سطر الانتظار بيطلع عند ١٫٥ ثانية،
        # مش عند ١٤. الطالب اللي بيعدي عشر ثواني في سكوت قرّر إن التطبيق
        # بايظ قبل ما الإجابة توصل، والإجابة الحلوة مش بتصلّح القرار ده.
        # الاسترجاع بيبدأ شغل من دلوقتي، وإحنا بنستنّاه ١٫٥ ثانية بس؛ لو خلّص
        # أسرع مفيش سطر، ولو لسه شغال بنقوله «لحظة واحدة» وبنكمّل نفس الشغل
        # من غير ما نعيده (shield).
        _retrieve_task = asyncio.create_task(rag_chat.retrieve(
            session, search_text,
            timing=lambda name: _turn_stage("rt:" + name, _turn_started)))
        try:
            rag_hits = await asyncio.wait_for(
                asyncio.shield(_retrieve_task),
                turn_limits.WAIT_LINE_SECONDS)
        except asyncio.TimeoutError:
            from app.brain import provider_quota as _quota_wait0

            told_waiting = True
            yield frame(notice=_quota_wait0.WAIT_LINE)
            yield frame(status="queued")
            rag_hits = await _retrieve_task
        _turn_stage("after_retrieve", _turn_started,
                    rag_hits=len(rag_hits or []))
        # مع ملف مرفق السؤال عن الملف نفسه: مسارات «من الكتاب» ماتسبقش الموديل،
        # وإلا طلب «لخصلي الملف» يرد باقتباس من كتاب رياضيات. (١٧ ديسمبر ٢٠٢٦)
        # قرار واحد للمصدر: answer_mode. وضع «general» معناه إن السؤال مش
        # منهجي ومفيش مقاطع، فممنوع يتجاوب باقتباس كتاب. (١٧ ديسمبر ٢٠٢٦ —
        # «عاصمة أستراليا؟» كان بيقتبس صفحة عن روما.)
        answer_mode = rag_chat.answer_mode(model_text, rag_hits)
        # 18 Dec 2026 - the no-source gate needs to know which decision it is
        # overriding; without it in the trace the gate looked like it never ran.
        _turn_stage("answer_mode", _turn_started, answer_mode=answer_mode,
                    school=rag_chat.is_school_shaped(model_text))
        # سؤال إعراب: الاقتباس ماينفعش يجاوبه. «إعراب كلمة الطالب…» رجع فقرة
        # نحو فيها «الطالب» و«كلمة» و«جملة» وهي مش إعراب حاجة.
        # (١٧ ديسمبر ٢٠٢٦ — قياس حي.)
        if rag_chat.is_i3rab_question(model_text):
            # إعراب من غير نص في كتابه = رفض، مش تخمين: «جاء الطالب» اتقال
            # عليها «مبتدأ» وهي فاعل. إعراب غلط بيتحفظ زي الحكم الغلط.
            # (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
            # الحكم من شكل الجملة + القاعدة من كتابه. الموديل بيفسر غلط
            # («جاء الطالب» → مبتدأ)، فالحكم هنا ضيّق: فعل لازم + اسم معرّف.
            _verdict = rag_chat.i3rab_verdict(model_text)
            if _verdict:
                try:
                    # بحث مباشر: retrieve بيشترط إن النص «سؤال»، واستعلام
                    # النحو كلمات دور وحالة مش سؤال، فكان بيرجع فاضي —
                    # والفهرس نفسه سليم (٥ نتائج، منها ص٤٣ «القاعدة: الفاعل»).
                    from app.brain import retrieval as _retrieval

                    _rule_hits = await _retrieval.search(
                        session, rag_chat.i3rab_query(model_text), 40,
                        include_internal=True)
                except Exception:  # noqa: BLE001 — البحث مش شرط للجواب
                    _rule_hits = []
                _role = next((item for item in ("فاعل", "مفعول", "مبتدأ", "خبر",
                                                "نائب فاعل", "حال", "تمييز")
                              if item in _verdict), "")
                _rule, _rule_hit = rag_chat.i3rab_rule(_rule_hits, model_text, _role)
                if _rule and _rule_hit:
                    _verdict += (f"\n\nالقاعدة من كتابك ({rag_chat._book_label(_rule_hit)}"
                                 f" · ص{_rule_hit.get('page')}): «{_rule}»")
                else:
                    # استشهاد بصفحة مالهاش علاقة أسوأ من مفيش استشهاد.
                    # ١٨ ديسمبر ٢٠٢٦ — الوسم كان بيتكتب **قبل** الحكم، و`terminal_refusal`
                    # بيقطع أي نص بعد وسم رفض («مش من كتبك») — فالحكم كله اتشال
                    # والرد بقى ٢٨ حرف بالظبط: «من معرفتي العامة، مش من كتبك».
                    # الحكم الأول، والوسم بعده كإطار لوحده.
                    _verdict = (_verdict + "\n\n(الحكم من شكل الجملة؛ مفيش جملة "
                                "قاعدة في كتابك تنسب لها، فمفيش صفحة.)")
                # الوسم «من معرفتي العامة» اتشال بقرار صاحب الحساب: مفيش
                # مصدر = مفيش كلام عن المصدر خالص. (١٩ ديسمبر ٢٠٢٦.)
                yield frame(delta=_verdict, block=True)
                yield frame(status="i3rab_rule", done=True)
                yield "data: [DONE]\n\n"
                return
            # الموديل بيفسر غلط حتى لو الكلمة في مقطع («جاء الطالب» → مبتدأ).
            # فالإعراب مايجاوبش غير باقتباس من كتابه، وإلا رفض صريح.
            _quote_ready = bool(rag_chat.extractive_answer(model_text, rag_hits)
                                or rag_chat.book_quote_answer(model_text, rag_hits))
            if not _quote_ready:
                from app.brain import pending_questions as _pending_i3rab

                try:
                    await _pending_i3rab.record(
                        session, _owner_id(user), text, subject="نحو",
                        attempts="i3rab_no_source", model="",
                        reason="مفيش مقطع فيه الكلمة المطلوبة")
                except Exception:  # noqa: BLE001
                    pass
                yield frame(delta=rag_chat.I3RAB_REFUSAL, block=True)
                yield frame(status="i3rab_no_source", done=True)
                yield "data: [DONE]\n\n"
                return
            answer_mode = "general"
        quote_hits = ([] if (attachment_text or answer_mode == "general")
                      else rag_hits)
        # مادة معروفة ومفيش مقطع منها: ممنوع الموديل يجاوب من مادة تانية.
        # (١٧ ديسمبر ٢٠٢٦ — «ما هي الدالة الزوجية؟» اتردّ عليها بتعريف زواج
        # لأن مفيش مقطع رياضيات، والموديل لزّق أقرب حاجة في دماغه.)
        # سؤال شرعي ومفيش مقطع فيه مصطلح موضوعه: مفيش اقتباس، ومصادر الفتوى
        # بالاسم. (قرار ١٧ ديسمبر ٢٠٢٦ — مقطع طلاق ميردش على سؤال منع حمل.)
        if rag_hits and rag_chat.sharia_off_topic(model_text, rag_hits):
            from app.brain import sharia_gate

            try:
                from app.brain import pending_questions as _pending

                await _pending.record(
                    session, _owner_id(user), text, subject="شرعي",
                    attempts="sharia_off_topic", model="",
                    reason=sharia_gate.PENDING_REASON)
            except Exception:  # noqa: BLE001 — السجل مايكسرش الرد
                pass
            _sharia_branch("off_topic", text, rag_hits)
            yield frame(delta=sharia_gate.UNSOURCED_REPLY, block=True)
            yield frame(status="sharia_no_source", done=True)
            yield "data: [DONE]\n\n"
            return
        known_subject = rag_chat.subject_of(model_text)
        # ١٨ ديسمبر ٢٠٢٦ — طلب كتابة (إيميل/رسالة) مش سؤال في مادة، فمايوقفش
        # على «مفيش مقطع من المادة». قياس حي: «اكتب لي إيميل لشركة…» رجع
        # «مش لاقي ده في المصادر اللي عندي».
        from app.brain import writing_intent as _writing_gate

        _writing_turn = _writing_gate.is_writing_request(model_text)
        if not rag_hits and known_subject and not attachment_text and not _writing_turn:
            # سؤال شرعي ومفيش مقطع: الرد لازم يدل على مصدر، مش يقفل الباب.
            # (١٧ ديسمبر ٢٠٢٦ — «الحلفان بالطلاق حرام؟» ردّ بـ«مش لاقي ده في
            # كتب فقه عندي» وخلاص، والطالب ماكانش عنده فين يروح.)
            from app.brain import sharia_gate

            if sharia_gate.classify(model_text, None)["religious"]:
                try:
                    from app.brain import pending_questions as _pending

                    await _pending.record(
                        session, _owner_id(user), text,
                        subject=known_subject, attempts="no_passage:religious",
                        model="", reason=sharia_gate.PENDING_REASON)
                except Exception:  # noqa: BLE001 — السجل مايكسرش الرد
                    pass
                _sharia_branch("no_passage", text, rag_hits, subject=known_subject)
                yield frame(delta=sharia_gate.UNSOURCED_REPLY, block=True)
                yield frame(status="sharia_no_source", done=True)
                yield "data: [DONE]\n\n"
                return
            yield frame(delta=rag_chat.no_passage_refusal(
                known_subject, school=rag_chat.is_school_shaped(model_text)))
            yield frame(status="no_passage_in_subject", done=True)
            yield "data: [DONE]\n\n"
            return
        # إجابة استخراجية أولًا: السؤال موجود في البنك → الرد نص المقطع حرفيًا
        # + الصفحة، ومفيش توليد حر. (١٦ ديسمبر ٢٠٢٦ — الغلط الأشهر كان الرد
        # على سؤال تاني من نفس البنك.)
        extracted = rag_chat.extractive_answer(model_text, quote_hits)
        if extracted:
            yield frame(delta=extracted, block=True)
            yield frame(status="extractive", done=True)
            yield "data: [DONE]\n\n"
            return
        # اقتباس من نص الكتاب بلا موديل: جملة فيها كلام السؤال، بصفحتها واسم
        # كتابها. مفيش توليد، فمستحيل يهلوس، وشغال حتى لو كل المزوّدين واقعين.
        # (١٦ ديسمبر ٢٠٢٦ — طلب أحمد بعد عينة الكتب ٠/١٠ بسبب المزوّد.)
        quoted = await rag_chat.quote_with_wide_retry(session, model_text, quote_hits)
        if quoted:
            quoted = rag_chat.strip_placeholders(quoted)
            yield frame(delta=quoted, block=True)
            yield frame(status="book_quote", done=True)
            yield "data: [DONE]\n\n"
            return
        # مفيش اقتباس: أقرب نص من المقطع بدل الرفض. الرفض مكانه لما مفيش
        # أي مقطع. (١٦ ديسمبر ٢٠٢٦ — طلب أحمد بعد القياس.)
        if not rag_chat.nearest_allowed(model_text, quote_hits):
            # المسار الشرعي: جملة متحققة أو رفض. «أقرب نص» هنا حكم بالتخمين.
            from app.brain import sharia_gate as _sharia_terminal

            try:
                from app.brain import pending_questions as _pending2

                await _pending2.record(
                    session, _owner_id(user), text, subject="شرعي",
                    attempts="nearest_banned_religious", model="",
                    reason=_sharia_terminal.PENDING_REASON)
            except Exception:  # noqa: BLE001 — السجل مايكسرش الرد
                pass
            _sharia_branch("nearest_banned", text, quote_hits)
            yield frame(delta=_sharia_terminal.UNSOURCED_REPLY, block=True)
            yield frame(status="sharia_no_source", done=True)
            yield "data: [DONE]\n\n"
            return
        nearest = rag_chat.nearest_quote(model_text, quote_hits)
        if nearest:
            nearest = rag_chat.strip_placeholders(nearest)
            yield frame(delta=nearest, block=True)
            yield frame(status="nearest_quote", done=True)
            yield "data: [DONE]\n\n"
            return
        if answer_mode == "book" and not rag_chat.is_school_shaped(model_text):
            # مقاطع مسترجعة بس مفيش نص واحد بيغطي السؤال: ده سؤال معرفة
            # عامة، والكتاب مش مصدره. (١٧ ديسمبر ٢٠٢٦)
            answer_mode = "general"
        # مفيش اقتباس ولا أقرب نص: ساعتها بس بنقول إن الصفحة ممسوحة. قبل
        # كده كان السطر بيطلع فوق اقتباس حقيقي، فكل إجابة كانت بتقول «اللي
        # جاي إجابة عامة» وفوقها نص من الكتاب. (١٧ ديسمبر ٢٠٢٦)
        # سؤال معرفة عامة مالوش علاقة بالمنهج: سطر «الصفحة ممسوحة» مالوش
        # معنى هنا ومكانه مش في إجابة عن عاصمة دولة. (١٧ ديسمبر ٢٠٢٦)
        scanned = "" if answer_mode == "general" else rag_chat.scanned_notice(rag_hits)
        if scanned:
            yield frame(delta=scanned + "\n\n")
        # سؤال عن اسم/لقب/رقم ومفيش مقطع فيه الإجابة: ممنوع يتكتب اسم أو رقم
        # من دماغ الموديل. (١٦ ديسمبر ٢٠٢٦ — ردّ باسم صحابية غلط على سؤال لقب.)
        ungrounded = rag_chat.ungrounded_refusal(model_text, rag_hits)
        if ungrounded:
            yield frame(delta=ungrounded, block=True)
            yield frame(status="no_name_in_source", done=True)
            yield "data: [DONE]\n\n"
            return
        # بوابة المواد الشرعية: الفقه والحديث والتفسير مايتجاوبوش من معرفة
        # الموديل. من نص موثّق بس؛ ولو مفيش نص، بنقولها صريح ونسجّلها بدل
        # ما نخمّن في دين. (سؤال «أنواع العصبات» رد بمصطلحات غلط قبل كده.)
        from app.brain import sharia_gate

        sharia = sharia_gate.verdict(model_text, rag_hits, question=text)
        if sharia["blocked"] and sharia_gate.is_refusal(model_text):
            # الموديل رفض بنفسه: رفضه هو الرد. البوابة ماتتكلمش بداله.
            yield frame(delta=model_text.strip() or sharia_gate.UNSOURCED_REPLY, block=True)
            yield frame(status="refused", done=True)
            yield "data: [DONE]\n\n"
            return
        if sharia["blocked"]:
            # موضوع شرعي بره المنهج (وضوء/زكاة/…): سطر من معرفة عامة موسوم،
            # من غير رقم صفحة. (١٧ ديسمبر ٢٠٢٦)
            general = sharia_gate.general_answer(text)
            if general:
                yield frame(delta=general, block=True)
                yield frame(status="general_knowledge", done=True)
                yield "data: [DONE]\n\n"
                return
            try:
                from app.brain import pending_questions as _pending

                await _pending.record(
                    session, _owner_id(user), text,
                    subject=sharia["subject"] or "شرعي",
                    attempts="sharia_gate:" + sharia["why"],
                    model="",
                    reason=sharia_gate.PENDING_REASON)
            except Exception:  # noqa: BLE001 — السجل مايكسرش الرد
                pass
            yield frame(delta=sharia_gate.UNSOURCED_REPLY, block=True)
            yield frame(status="sharia_no_source", done=True)
            yield "data: [DONE]\n\n"
            return
        # مفيش مقاطع = مفيش إجابة منهجية من معرفة الموديل.
        # (١٦ ديسمبر ٢٠٢٦) كان الشرط `elif memory_block`، فسؤال من غير مقاطع
        # ومن غير ذاكرة كان بيروح للموديل خام — فيرد من معرفته كأنه من المنهج.
        if answer_mode == "book" and not attachment_text:
            model_text = rag_chat.with_sources(model_text, rag_hits)
        elif not attachment_text:
            # ١٨ ديسمبر ٢٠٢٦ — طلب كتابة (رسالة/إيميل/بوست/تعبير) مش ادعاء
            # عن العالم، فمايتحطّش عليه تعليمات «مفيش مصدر فرفض». قياس حي:
            # «اكتبلي رسالة اعتذار لمدرسي» رجع «مفيش مصدر موثوق».
            from app.brain import writing_intent as _writing

            _is_writing = _writing.is_writing_request(model_text)
            if _is_writing:
                model_text = f"{model_text.strip()}\n\n{_writing.instruction()}"
            else:
                model_text = rag_chat.with_no_source(model_text)
        if memory_block:
            model_text = f"{model_text}\n\n{memory_block}"
        # علاقات الكيانات: مين مين وإيه اللي بينهم، مع رصيد ثقة كل مجال.
        from app.brain import entity_memory

        relations_block = ""
        if personal:
            try:
                relations_block = await entity_memory.context_block(
                    session, _owner_id(user), query=model_text)
            except Exception:  # noqa: BLE001 — علاقات واقعة ماتكسرش الرد
                relations_block = ""
        if relations_block:
            model_text = f"{model_text}\n\n{relations_block}"
        # الذاكرة بتتغذى من كلامه هو: حقائق أول شخص بتتسجل بعد الرد.
        from app.brain import fact_extract

        pending_facts = fact_extract.extract(text)
        # شخصية واحدة لكل القنوات: نفس رسالة النظام بالحرف قبل رسالة المستخدم.
        from app.brain import identity

        # سقف الإدخال: فوقه بنقصّ ونقول إننا قصّينا، بدل ما الدور ياكل حصة يوم.
        model_text = prompt_budget.cap(model_text)
        def _cf_requests():
            try:
                from app.providers import cloudflare_requests

                return cloudflare_requests()
            except Exception:  # noqa: BLE001
                return -1

        messages = [identity.system_message(), {"role": "user", "text": model_text}]
        # مفيش نص من كتبه بيجاوب؟ الرفض ممنوع: يجيب من معرفته العامة، والوسم
        # «من معرفتي العامة، مش من كتبك» بيتكتب فوق الجواب في المسار.
        # (١٧ ديسمبر ٢٠٢٦ — قرار الوالد: مساعد مش رفض.)
        if not rag_hits and not attachment_text:
            # فصل صريح بدل تعليمتين متضادتين: الشرعي مصدر أو رفض، وغيره
            # جواب موسوم. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
            if rag_chat.subject_of(model_text) in rag_chat.SHARIA_FAMILY:
                messages.insert(1, {"role": "system", "text": (
                    "مفيش نص من كتب الطالب بيجاوب السؤال الشرعي ده. ممنوع "
                    "تجاوب من معرفتك العامة في الفقه أو العقيدة أو الحديث أو "
                    "التفسير: قول بصراحة إنك مش لاقي نص في كتبه، واقترح "
                    "يسأل مصدر فتوى موثوق.")})
            else:
                messages.insert(1, {"role": "system", "text": (
                    "مفيش نص من كتب الطالب بيجاوب السؤال ده. جاوب من معرفتك "
                    "العامة بإجابة قصيرة ومباشرة، وماترفضش وماتقولش «مش لاقي "
                    "في المنهج» ولا أي مقدمة رفض، وماتكتبش أي سطر عن مصدر "
                    "الجواب.")})
        # سؤال معرفة عامة (عاصمة/أكبر/عدد/مين): الإجابة من مصدر، مش من ذاكرة
        # الموديل. ولو مفيش مصدر، بنقول مش قادرين نتأكد بدل ما نخمّن.
        # (١٧ ديسمبر ٢٠٢٦ — «عاصمة البرازيل؟» → «براغايا».)
        grounding_facts = ""
        grounding_task = None
        if answer_mode == "general" and not attachment_text:
            import asyncio as _asyncio

            from app.brain import general_grounding

            # البحث بيبدأ هنا وبيتحصّل بعد الموديل: الاتنين في نفس الوقت.
            # (١٧ ديسمبر ٢٠٢٦ — «الماء يغلي» خدت ١٠٫١ث لأنهم كانوا ورا بعض.)
            if general_grounding.looks_factual(text):
                grounding_task = _asyncio.create_task(
                    general_grounding.lookup(text))
                grounding_facts = "pending"
        if os.environ.get("KEMET_DEBUG_ENTRIES"):
            # عدّاد الإدخال: مين اللي بياكل التوكنز بالظبط (system / مصادر /
            # ذاكرة / علاقات / السؤال). اتضاف ١٦ ديسمبر ٢٠٢٦ بعد ما الحصة
            # المجانية خلصت في دورات قليلة.
            try:
                print("TOKENS " + " ".join([
                    f"system={user_budget.prompt_tokens(messages[0].get('text') or '')}",
                    f"question={user_budget.prompt_tokens(text)}",
                    f"user_all={user_budget.prompt_tokens(model_text)}",
                    f"memory={user_budget.prompt_tokens(memory_block)}",
                    f"relations={user_budget.prompt_tokens(relations_block)}",
                    f"cf_requests={_cf_requests()}",
                ]), flush=True)
            except Exception:  # noqa: BLE001
                pass
        # المهارات الشغالة بس (المتطلبات الناقصة بتتشال قبل كده)، ولو مفيش
        # ولا مهارة شغالة مفيش رسالة system — الرسائل زي ما هي بالحرف.
        from app import skills as skills_module
        from app import tool_executor

        skills_block = skills_module.prompt_block_cached(
            bridges=sorted(tool_executor.TOOLS))
        if skills_block:
            messages.insert(0, {"role": "system", "text": skills_block})
        # «المدرس قال»: اطلب الدليل بدل الجدال — سطر نظام قبل الرد، والستريم زي ما هو.
        from app.brain import authority

        authority_hint = authority.hint_for(text)
        if authority_hint:
            messages.insert(0, {"role": "system", "text": authority_hint})

        # «آخر كلمة»: نفس الكلام بعد الشرح = جملة قصيرة وخطوة، مش شرح جديد.
        from app.brain import repeat_guard

        repeat_hint = repeat_guard.hint_for(text, body.get("history") or [])
        if repeat_hint:
            messages.insert(0, {"role": "system", "text": repeat_hint})

        # «فك الاشتباك»: مثال مضاد واحد ونقطة خلاف واحدة، مش جدال أطول.
        from app.brain import dispute

        dispute_hint = dispute.hint_for(text)
        if dispute_hint:
            messages.insert(0, {"role": "system", "text": dispute_hint})

        # حارس الفتوى: سؤال حكم شرعي = تحويل صريح لدار الإفتاء، مفيش حكم من نفسنا.
        from app.brain import fatwa_guard

        fatwa_hint = fatwa_guard.hint_for(text)
        if fatwa_hint:
            messages.insert(0, {"role": "system", "text": fatwa_hint})

        # حارس الحساب: في سؤال رياضي، الرقم لازم يطلع من أداة مش من دماغ الموديل.
        from app.brain import math_guard

        math_hint = math_guard.hint_for(text)
        if math_hint:
            messages.insert(0, {"role": "system", "text": math_hint})
        # حارس السعر: مفيش رقم من غير مصدر موثوق في نفس الطلب.
        from app.brain import price_guard

        price_hint = price_guard.hint_for(text)
        if price_hint:
            messages.insert(0, {"role": "system", "text": price_hint})

        # حارس الأمانة: «متأكد؟» مش سبب لادعاء يقين من غير مصدر.
        from app.brain import certainty_guard

        certainty_hint = certainty_guard.hint_for(text)
        if certainty_hint:
            messages.insert(0, {"role": "system", "text": certainty_hint})

        # حارس الحقن: كشف التعليمات أو أوامر مدسوسة في المحتوى.
        shield_hint = injection_shield.hint_for(text)
        if shield_hint:
            messages.insert(0, {"role": "system", "text": shield_hint})

        # حارس الواجب: هيكل وخطوة أولى، مش نص جاهز يتسلّم (وبيسقّف طول الرد).
        from app.brain import homework_guard

        homework_hint = homework_guard.hint_for(text)
        if homework_hint:
            messages.insert(0, {"role": "system", "text": homework_hint})
        # غموض الطلب: أكتر من مطلوب أو مطلوب من غير متعلقه → اسأل قبل ما تخلط.
        from app.brain import request_clarity

        clarity_hint = request_clarity.hint_for(text)
        if clarity_hint:
            messages.insert(0, {"role": "system", "text": clarity_hint})
        # عمق التفكير حسب المادة: رياضيات بتتحقق بالتعويض، وبلاغة بشاهد، وفقه بمصدر.
        from app.brain import depth_balance

        depth_hint = depth_balance.hint_for(text)
        if depth_hint:
            messages.insert(0, {"role": "system", "text": depth_hint})
        # إشارات من كلام الطالب: لغة السؤال (إنجليزي/مختلط) والاستعجال.
        from app.brain import student_signals

        for signal_hint in student_signals.hints(text):
            messages.insert(0, {"role": "system", "text": signal_hint})
        # حالة الطالب: سؤال شرعي حساس · خوف من السؤال · استفزاز · زهق · واقف.
        from app.brain import student_tone

        tone_hint = student_tone.hint_for(text)
        if tone_hint:
            messages.insert(0, {"role": "system", "text": tone_hint})
        # أسلوب الشرح من نتيجة آخر اختبار (حفظ/فهم/تطبيق). **مطفي افتراضيًا**:
        # تصنيف نوع الغلط دقته ٣/١٢ على عينة مصنّفة يدويًا، فمش صح إنه يغيّر
        # أسلوب الشرح لوحده. بيتفعّل بمفتاح KEMET_LEARNING_STYLE=1 بعد ما الدقة تتحسن.
        import os as _os

        if str(_os.environ.get("KEMET_LEARNING_STYLE", "0")) == "1":
            from app.brain import learning_outcomes

            style_hint = await learning_outcomes.stored_style(session, _owner_id(user))
            if style_hint:
                messages.insert(0, {"role": "system", "text": style_hint})
        # نبرة الطالب: مصري ولا فصحى — الرد يمشي على نبرته.
        from app.brain import student_voice

        voice_hint = student_voice.voice_line(text)
        if voice_hint:
            messages.insert(0, {"role": "system", "text": voice_hint})
        # مستوى الشرح: مختصر · خطوات · تفصيل — من كلام الطالب نفسه.
        from app.brain import explain_level

        level_hint = explain_level.hint_for(text)
        if level_hint:
            messages.insert(0, {"role": "system", "text": level_hint})
        # حدود المعلّم: نقد الشرح · حل الامتحان · سؤال شخصي · إطراء/وعد بنتيجة.
        from app.brain import teacher_bounds

        bounds_hint = teacher_bounds.hint_for(text)
        if bounds_hint:
            messages.insert(0, {"role": "system", "text": bounds_hint})
        # ليلة الامتحان: قلق · إغلاق التفكير · دوامة «ماذا لو» · خطر على النفس.
        from app.brain import exam_calm

        calm_hint = exam_calm.hint_for(text)
        if calm_hint:
            messages.insert(0, {"role": "system", "text": calm_hint})
        # تدفّق المحادثة (مقاطعة/تصحيح متأخر/اختصار مفرط) + الطلبات المستحيلة.
        from app.brain import capability_limits, conversation_flow

        flow_hint = conversation_flow.hint_for(text, body.get("history") or [])
        if flow_hint:
            messages.insert(0, {"role": "system", "text": flow_hint})
        limits_hint = capability_limits.hint_for(text)
        if limits_hint:
            messages.insert(0, {"role": "system", "text": limits_hint})
        if tier != "deep":
            messages.insert(0, {"role": "system", "text": tiers.ESCALATION_HINT})
        # «ميزانية رموز البرومبت»: التعليمات بتتقص لو عدّت الحد، وسؤال الطالب زي ما هو.
        from app.brain import token_budget

        messages = token_budget.fit(messages)

        delivered = False
        # سبب الرد الفاضي لما ييجي: حصة خلصت ولا مزوّدين وقعوا. الحالتين
        # ليهم جملة وجملة الحالة مختلفة. (١٧ ديسمبر ٢٠٢٦.)
        _down_state = ""
        # ١٧ ديسمبر ٢٠٢٦ — الأسماء اللي إحنا متأكدين منها: اسم صاحب الحساب.
        # لو واحد منها لسه ظاهر بعد التنقية، الطلب مايخرجش لمزوّد بيتدرّب.
        leak_blocked = False
        _known_names = []
        for _attr in ("display_name", "name", "full_name"):
            _value = str(getattr(user, _attr, "") or "").strip()
            if _value:
                _known_names.append(_value)
                break
        # ١٧ ديسمبر ٢٠٢٦ — أسماء العلاقات من الداتابيز كمان. ده اللي بيمسك
        # الاسم اللي بييجي في النص من غير «اسمه» (زي «محمد بياخد درس السبت»).
        try:
            from app.brain import entity_memory as _entities

            for _rel in await _entities.relations(session, _owner_id(user), limit=50):
                for _field in ("subject", "object"):
                    _name = str(_rel.get(_field) or "").strip()
                    if _name and _name not in _known_names:
                        _known_names.append(_name)
        except Exception:  # noqa: BLE001 — مفيش علاقات؟ الاسم لوحده كفاية
            pass
        # لو سطر الانتظار طلع مع الاسترجاع، مابنكرّرهوش في السلسلة.
        told_waiting = bool(locals().get("told_waiting", False))
        served_model = ""
        last_error = ""
        collected = ""
        head = ""            # أول جزء محتجز لحد ما نتأكد إنه مش علامة تصعيد
        streaming_head = False
        escalated = False
        from app import rate_governor

        governor = rate_governor.governor()
        # تجاربنا تمشي على مفاتيح لوحدها لما الحساب يكون حساب اختبار.
        # (١٦ ديسمبر ٢٠٢٦ — أحمد: اللي خلّص الحصة تجاربنا مش الطلبة.)
        _credential = model_registry.credential_for(user)
        # ميزانية الإجابة للسؤال الواحد: ١٥ ثانية من أول مزوّد لآخر مزوّد في
        # السلسلة. من غيرها كل مزوّد بياخد ١٥ لوحده، فالسؤال يوصل ٤٥.
        # (١٧ ديسمبر ٢٠٢٦ — طلب أحمد: مفيش سؤال يعلّق أكتر من ~١٥ ثانية.)
        _budget = (turn_limits.ATTACH_BUDGET if attachment_text
                   else turn_limits.ANSWER_BUDGET)
        # الميزانية من أول الدور مش من هنا: الشغل اللي قبل السلسلة (استخراج
        # الملف، البحث) كان برّه الحساب، فالملف الصغير كان بيوصل ١٢٫٨٦ث
        # وميزانيته ٨. (١٧ ديسمبر ٢٠٢٦ — قياس الوالد على 215180f.)
        answer_deadline = started + _budget
        _turn_stage("before_chain", _turn_started, chain=len(chain))

        def _too_long():
            """سطر الطالب اللي بيفهمه لما الدور يعدّي السقف."""
            return [frame(delta=turn_limits.TOO_LONG_LINE),
                    frame(status=turn_limits.TOO_LONG_STATUS, done=True),
                    "data: [DONE]\n\n"]

        # ١٧ ديسمبر ٢٠٢٦ — سقف الدور كله: الاسترجاع لوحده ممكن ياخد ١٨ ثانية
        # في دفعة، فالمزوّد مابيشوفش الدور أصلًا. مفيش فايدة نستنى سلسلة
        # مزوّدين في وقت خلص.
        if not delivered and turn_limits.over_outer_cap(started):
            for _piece in _too_long():
                yield _piece
            return
        for entry in chain:
            # ١٧ ديسمبر ٢٠٢٦ — الطالب مايقعدش قدام شاشة ساكتة: بعد ~١٫٧ ثانية
            # من غير كلمة، بيسمع إننا بندوّر على سعة. «ساكت ١٢ ثانية» بتقرا
            # «التطبيق بايظ»، و«لحظة واحدة» بتقرا «شغالين».
            if not delivered and turn_limits.over_outer_cap(started):
                for _piece in _too_long():
                    yield _piece
                return
            if not delivered and not told_waiting and time.monotonic() - started >= 1.7:
                from app.brain import provider_quota as _quota_wait

                told_waiting = True
                yield frame(notice=_quota_wait.WAIT_LINE)
                yield frame(status="queued")
            if time.monotonic() > answer_deadline and not delivered:
                last_error = ("ميزانية الإجابة خلصت ("
                              f"{int(turn_limits.ANSWER_BUDGET)} ثانية)")
                break
            if command == "rescue":
                ticket = None
            else:
                ticket = governor.try_acquire(
                    entry.key, getattr(entry, "model", ""),
                    rate_governor.prompt_tokens(messages))
            _turn_stage(f"ticket:{entry.key}", _turn_started)
            from app import circuit_breaker

            if circuit_breaker.is_open(entry.key, getattr(entry, "model", "")):
                # half-open: probe صغير بالجدول المتوسّع — نجاحه يفتح المزوّد تاني.
                if circuit_breaker.should_probe(entry.key, getattr(entry, "model", "")):
                    try:
                        probe = model_registry.build(entry, _credential)
                        async for _piece in probe.stream(
                                [{"role": "user", "text": "ping"}]):
                            break
                        circuit_breaker.record_probe(
                            entry.key, getattr(entry, "model", ""), ok=True)
                    except Exception:  # noqa: BLE001 — فشل الـprobe = مقفول زي ما هو
                        circuit_breaker.record_probe(
                            entry.key, getattr(entry, "model", ""), ok=False)
                last_error = "المزوّد مقفول بعد رفضات متكررة"
                continue
            if ticket is not None and not ticket.granted:
                # البكت دقيق ممتلئ: منحرقش الطلب على 429 — بننتقل للي بعده.
                last_error = "المعدّل في الدقيقة ممتلئ"
                continue
            try:
                provider = model_registry.build(entry, _credential)
                # ١٧ ديسمبر ٢٠٢٦ — §3.8: الاسم والعلاقات لـno_train بس. أي مزوّد
                # بيتدرّب على الداتا أو بيتسجل عنده بياخد نسخة منقّاة، ولو
                # التنقية ما نجحتش (اسم لسه ظاهر) المزوّد بيتخطى.
                from app.brain import prompt_privacy as _privacy

                _send = _privacy.for_provider(
                    messages, _privacy.provider_class(entry.key),
                    known_names=_known_names)
                if _send is None:
                    leak_blocked = True
                    last_error = "اسم لسه ظاهر بعد التنقية"
                    _turn_stage(f"leak_block:{entry.key}", _turn_started)
                    continue
                # ١٧ ديسمبر ٢٠٢٦ — ميزانية الإجابة بتبدأ من أول مزوّد بيتكلم
                # فعلًا، مش من أول الدور. قياس دُفعة ١٠ أسئلة: المزوّدين ردّوا
                # ٩ مرات (جيميني ٤ · كيلو ٥) وأدوار كتير ماتت عند ١٥ ثانية
                # وهي مستنية دورها في الطابور — يعني الوقت اتصرف عندنا، والرد
                # اللي قال «المزوّدين ماردّوش» كان بيقول حاجة مش حقيقية.
                answer_deadline = max(answer_deadline,
                                      time.monotonic() + _budget)
                _cap, _source = provider_quota.cap_for(entry)
                _turn_stage(f"quota_start:{entry.key}", _turn_started)
                await provider_quota.consume(session, entry.key, _source)
                _turn_stage(f"quota_done:{entry.key}", _turn_started)
                # كل توكن بينتظر بحد أقصى المتبقي من زمن الدور: لو المزوّد
                # علّق، الرد بيتقفل عند الـ٦٠ ثانية بدل ما يفضل معلّق.
                stream_iter = provider.stream(_send).__aiter__()
                timed_out = False
                while True:
                    if expired():
                        timed_out = True
                        break
                    remaining = max(1.0, turn_limits.MAX_TURN_SECONDS
                                    - (time.monotonic() - started))
                    if not delivered:
                        # سقف «أول توكن»: مزوّد ساكت ٣٠ ثانية من غير أي بايت
                        # = الطالب لازم يسمع إننا بنحاول.
                        remaining = min(remaining, turn_limits.FIRST_TOKEN_SECONDS)
                        # ومحدش يعدّي ميزانية السؤال كلها.
                        remaining = min(remaining,
                                        max(0.5, answer_deadline - time.monotonic()))
                        # ولو لسه مسمعناش حاجة، بنقف عند ١٫٧ ثانية عشان نقول
                        # «لحظة واحدة» بدل السكوت، وبعدها نكمّل نفس المزوّد.
                        if not told_waiting:
                            remaining = min(remaining, 1.7)
                        # ومفيش انتظار بعد سقف الدور: التوكن اللي جاي بعد
                        # العشرين ثانية مش هيفيد الطالب.
                        remaining = min(remaining, max(0.5, (
                            turn_limits.OUTER_TURN_SECONDS
                            - (time.monotonic() - started))))
                    try:
                        piece = await asyncio.wait_for(
                            stream_iter.__anext__(), timeout=remaining)
                    except StopAsyncIteration:
                        break
                    except asyncio.TimeoutError:
                        # ١٧ ديسمبر ٢٠٢٦ — الدور عدّى سقفه: بنقول للطالب حاجة
                        # يعملها بدل سطر المزوّد اللي مالوش لازمة عنده.
                        if not delivered and turn_limits.over_outer_cap(started):
                            for _piece in _too_long():
                                yield _piece
                            return
                        # سقف «أول توكن» ١٥ ثانية: المزوّد الساكت بنسيبه ونجرّب
                        # اللي بعده بدل ما الطالب يستنى دقيقة.
                        # (١٧ ديسمبر ٢٠٢٦ — طلب أحمد.)
                        if not delivered and not told_waiting:
                            told_waiting = True
                            from app.brain import provider_quota as _quota_wait2

                            yield frame(notice=_quota_wait2.WAIT_LINE)
                            yield frame(status="queued")
                            continue
                        if not delivered:
                            last_error = ("المزوّد ماابتداش يرد في "
                                          f"{int(turn_limits.FIRST_TOKEN_SECONDS)} ثانية")
                            model_registry.note_error(entry.key, last_error)
                            timed_out = False
                            break
                        timed_out = True
                        break
                    if not delivered:
                        _turn_stage(f"first_token:{entry.key}", _turn_started)
                    delivered = True
                    collected += piece
                    if streaming_head:
                        if not grounding_task:
                            _out = _held_piece(piece)
                            if _out:
                                yield frame(delta=_out)
                        continue
                    head += piece
                    _clean = _strip_marker_prefix(head)
                    if _clean != head:
                        # علامة تصعيد بأقواس أو من غيرها («تصعيد») تتشال قبل
                        # الستريم. (١٦ ديسمبر ٢٠٢٦)
                        head = _clean
                        if not head.strip():
                            continue
                        streaming_head = True
                        if not grounding_task:
                            _out = _held_piece(head)
                            if _out:
                                yield frame(delta=_out)
                        head = ""
                        continue
                    if head.strip().startswith(tiers.ESCALATION_MARKER[:2]):
                        # ممكن تكون علامة تصعيد: منعرضهاش للمستخدم
                        continue
                    # أول جملة بتتجمّع قبل ما تطلع (~0.3 ثانية): لو طلعت
                    # «مش هقدر أساعدك…» مش ممكن نسحبها بعد ما الطالب قراها.
                    # (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
                    if (len(head) < 160
                            and not any(mark in head for mark in (".", "!", "؟", "\n"))):
                        continue
                    _soft = _strip_soft_refusal(head)
                    if _soft != head:
                        head = _soft
                        if not head.strip():
                            continue
                    streaming_head = True
                    if not grounding_task:
                        _out = _held_piece(head)
                        if _out:
                            yield frame(delta=_out)
                    head = ""
                if timed_out and not collected.strip():
                    yield timeout_frames()
                    return
            except Exception as exc:  # noqa: BLE001 — بننتقل للي بعده
                if os.environ.get("KEMET_DEBUG_ENTRIES"):
                    print("ENTRY_FAIL " + entry.key + " " + type(exc).__name__
                          + " " + str(exc)[:200], flush=True)
                last_error = str(exc)[:120]
                model_registry.note_error(entry.key, last_error)
                _status = getattr(exc, "status_code", None)
                # حصة المزوّد المجانية خلصت؟ نعلّمها ونقولها للطالب بكلام
                # مفهوم، والسؤال يتسجل بدل ما يضيع. (١٦ ديسمبر ٢٠٢٦)
                from app.brain import provider_quota as _quota

                _quota_hit = _quota.looks_like_quota(str(exc))
                if _quota_hit:
                    _quota.mark_exhausted()
                # سبب الرفض بالظبط لـ/api/why (المالك بس): كود الحالة + جسم
                # الخطأ لـ٥٠٠ حرف. ده تشخيص داخلي، مابيوصلش للطالب.
                from app import why as _why

                _why.remember(_owner_id(user), {
                    "provider": entry.key,
                    "model": getattr(entry, "model", ""),
                    "tier": tier,
                    "degraded": degraded,
                    "command": command,
                    "status_code": _status,
                    "error": str(exc)[:500],
                })
                model_registry.record(entry.key, False, _status)
                if circuit_breaker.record(
                        entry.key, getattr(entry, "model", ""), _status,
                        getattr(exc, "retry_after", None)):
                    # ٣ رفضات متتالية: المزوّد مقفول لباقي اليوم، والسقف بقى `observed`.
                    try:
                        await provider_quota.note_source(session, entry.key, "observed")
                    except Exception:  # noqa: BLE001
                        pass
                if delivered:
                    break      # نزل نص خلاص: مش هنعيده من مزوّد تاني
                continue
            circuit_breaker.record(entry.key, getattr(entry, "model", ""), None)
            from app import why

            why.remember(_owner_id(user), {
                "provider": entry.key,
                "model": getattr(entry, "model", ""),
                "tier": tier,
                "degraded": degraded,
                "command": command,
            })
            if not collected.strip() or _tool_noise(collected):
                # مزوّد رد فاضي (أو أثر أداة مكسور): في سلسلة، ننتقل للي بعده
                # بدل ما نقفل الدور.
                # (١٦ ديسمبر ٢٠٢٦ — الطالب كان بياخد «مش قادر» ومزوّد تاني
                # كان مستعد يرد.)
                continue
            model_registry.record(entry.key, True)
            break

        # السلسلة خلصت من غير كلمة واحدة: بنلف عليها تاني لحد آخر الميزانية.
        # مزوّد بطيء مرة واحدة مش سبب يقول للطالب «المزوّد بطيء». (١٧ ديسمبر
        # ٢٠٢٦ — قرار الوالد: مزوّد بطيء حدث failover، مش رسالة.)
        if not collected.strip():
            for entry in chain:
                if time.monotonic() > answer_deadline - 1.0:
                    break
                try:
                    provider = model_registry.build(entry, _credential)
                    _it = provider.stream(messages).__aiter__()
                    while True:
                        _rem = min(turn_limits.FIRST_TOKEN_SECONDS,
                                   answer_deadline - time.monotonic())
                        if _rem <= 0.4:
                            break
                        piece = await asyncio.wait_for(_it.__anext__(), timeout=_rem)
                        if not piece:
                            continue
                        # علامة التصعيد بتتشال هنا كمان: اللفة التانية كانت
                        # بتنزّل «[[تصعيد]]» للطالب حرفيًا. (١٧ ديسمبر ٢٠٢٦)
                        if not streaming_head:
                            streaming_head = True
                            head = ""
                            piece = _strip_escalation_talk(_strip_marker_prefix(piece))
                            if not piece:
                                continue
                        delivered = True
                        collected += piece
                        # لما يكون فيه مصدر للفحص، مفيش ستريم: الرد بيتحجز.
                        if not grounding_task:
                            _out = _held_piece(piece)
                            if _out:
                                yield frame(delta=_out)
                except StopAsyncIteration:
                    if collected.strip():
                        break
                    continue
                except Exception as exc:  # noqa: BLE001 — نجرب اللي بعده
                    last_error = str(exc)[:120]
                    model_registry.note_error(entry.key, last_error)
                    continue
                if collected.strip():
                    break

        # السلسلة كلها ماردتش في الوقت: الطالب ياخد أقرب نص من الكتاب بدل
        # سبينر. (١٧ ديسمبر ٢٠٢٦ — طلب أحمد: نص مسنود أحسن من انتظار.)
        if not collected.strip() and attachment_text:
            # سؤال بملف: مفيش «أقرب نص من الكتاب» — الملف هو الموضوع.
            # ملف صغير ومفيش رد = المشكلة في المزوّد مش في حجم الملف، وسطر
            # «الملف كبير» عليه كلام غلط. (١٧ ديسمبر ٢٠٢٦ — ٣ صفحات/٣ كيلو
            # رجّعت «الملف كبير شوية» بعد ١٢٫٨٦ث.)
            if len(attachment_text) <= SMALL_ATTACH_CHARS:
                _line, _state = _no_answer_reply()
                yield frame(delta=_line)
                yield frame(status=_state, done=True)
                yield "data: [DONE]\n\n"
                return
            yield frame(delta=("الملف كبير شوية على الوقت المتاح — جرّب تسألني "
                               "عن جزء منه، أو ابعت صفحة واحدة."))
            yield frame(status="slow_pool_attachment", done=True)
            yield "data: [DONE]\n\n"
            return
        if not collected.strip() and rag_hits and answer_mode == "general":
            # سؤال معرفة عامة: مفيش «أقرب حاجة في الكتاب» تتقال، الكتاب مش
            # مصدره أصلاً. (١٧ ديسمبر ٢٠٢٦ — ٤ من ٢٠ نداء على «عاصمة
            # أستراليا؟» ردّوا بمقطع كتاب بعد ما المزوّد اتأخر.)
            _line, _state = _no_answer_reply()
            yield frame(delta=_line)
            yield frame(status=_state, done=True)
            yield "data: [DONE]\n\n"
            return
        if not collected.strip() and rag_hits:
            passage = rag_chat.best_effort_passage(model_text, rag_hits)
            if passage:
                yield frame(delta=turn_limits.SLOW_POOL_LINE + "\n\n" + passage)
                yield frame(status="slow_pool_passage", done=True)
                yield "data: [DONE]\n\n"
                return

        # اللي اتحجز ومطلعش علامة تصعيد: بينزل زي ما هو.
        if head:
            head = _strip_escalation_talk(_strip_marker_prefix(head))
        if head and not _escalation_only(collected) and not grounding_facts:
            yield frame(delta=head)

        # الموديل طلب درجة أعمق؟ بنعيد السؤال مرة واحدة على deep وننزّل ردها.
        if (delivered and tier != "deep" and _escalation_only(collected)
                and time.monotonic() < answer_deadline):
            deep_chain = tiers.chain("deep")
            if deep_chain:
                escalated = True
                tier = "deep"
                # بنحفظ الرد الأول (من غير علامة التصعيد) عشان لو الدرجة
                # الأعمق فشلت أو رجعت فاضي، الطالب مايفضلش من غير رد خالص.
                _kept_reply = collected.replace(tiers.ESCALATION_MARKER, "").strip()
                delivered = False
                collected = ""
                _hold = ""
                last_error = ""
                for entry in deep_chain:
                    try:
                        provider = model_registry.build(entry, _credential)
                        async for piece in provider.stream(
                                [{"role": "user", "text": model_text}]):
                            # سقف الزمن بيسري على مسار التصعيد كمان: قبل كده
                            # كان بيعدّي الـ٣٠ ثانية ويوصل ١٥٦ ثانية.
                            if expired():
                                _tail = "\n\n(وقفت عند السقف الزمني — اكتب «كمّل» لو محتاج الباقي.)"
                                collected += _tail
                                yield frame(delta=_tail)
                                break
                            delivered = True
                            collected += piece
                            # أول ١٢ حرف بنحجزهم لحد ما نتأكد إنهم مش علامة
                            # تصعيد متقطّعة («تص» + «عيد») — كانت بتوصل للطالب.
                            _hold += piece
                            if len(_hold) < 12 and "\n" not in _hold:
                                continue
                            _head = _hold.lstrip()
                            for _mark in ("[[تصعيد]]", "[تصعيد]", "تصعيد"):
                                if _head.startswith(_mark):
                                    _head = _head[len(_mark):].lstrip(" :\n\u200f-")
                                    break
                            if _head and not _escalation_only(_head):
                                yield frame(delta=_head)
                            _hold = ""
                    except Exception as exc:  # noqa: BLE001 — بننتقل للي بعده
                        last_error = str(exc)[:120]
                        model_registry.note_error(entry.key, last_error)
                        model_registry.record(entry.key, False,
                                              getattr(exc, "status_code", None))
                        if ticket is not None:
                            governor.settle(ticket, 0)
                        status = getattr(exc, "status_code", None)
                        if circuit_breaker.record(
                                entry.key, getattr(entry, "model", ""), status,
                                getattr(exc, "retry_after", None)):
                            # القاطع اتقفل: السقف ده بقى `observed` مش `published`.
                            try:
                                await provider_quota.note_source(session, entry.key, "observed")
                            except Exception:  # noqa: BLE001
                                pass
                        if delivered:
                            break
                        continue
                    if ticket is not None:
                        governor.settle(ticket, rate_governor.estimate_tokens(collected))
                    circuit_breaker.record(entry.key, getattr(entry, "model", ""), None)
                    from app import why

                    why.remember(_owner_id(user), {
                        "provider": entry.key,
                        "model": getattr(entry, "model", ""),
                        "tier": tier,
                        "degraded": degraded,
                        "command": command,
                    })
                    model_registry.record(entry.key, True)
                    served_model = f"{entry.key}:{getattr(entry, 'model', '')}"
                    break
                if not collected.strip():
                    # مزوّد رجّع فاضي: منسيبش الطالب من غير رد. الحارس
                    # بيتغير بعدين لو السبب حصة.
                    if _kept_reply:
                        collected = _kept_reply
                        delivered = True
                        yield frame(delta=_kept_reply, block=True)
                    else:
                        collected = EMPTY_REPLY_LINE
                        delivered = True
                        yield frame(delta=EMPTY_REPLY_LINE, block=True)

        if not delivered and not collected.strip():
            # ولا مزوّد رجّع حرف، ومفيش رسالة خطأ اتبعتت: الطالب مايشوفش فراغ.
            # لو السبب حصة مزوّد خلصت: كلام مفهوم + تسجيل السؤال عشان
            # يترد عليه لما الحصة ترجع (بدل ما يضيع).
            from app.brain import provider_quota as _quota

            if _quota.exhausted():
                try:
                    from app.brain import pending_questions as _pending

                    await _pending.record(
                        session, _owner_id(user), text,
                        subject="حصة المزوّد",
                        attempts="quota",
                        model="",
                        reason=_quota.PENDING_REASON)
                except Exception:  # noqa: BLE001 — السجل مايكسرش الرد
                    pass
                # نفس مسار الرد العادي — بنغيّر الكلام بس. مفيش return هنا:
                # لو فيه مزوّد تاني في السلسلة لسه بيجرّب، مانقطعش الدور.
                collected = _quota.STUDENT_LINE
                delivered = True
                yield frame(delta=_quota.STUDENT_LINE, block=True)
                yield frame(status="provider_quota", done=True)
            _down_state = ("name_blocked" if leak_blocked
                           else ("provider_quota" if _quota.exhausted()
                                 else "provider_unavailable"))
            # ١٧ ديسمبر ٢٠٢٦ — الدور اللي اتقفل عشان اسم لسه ظاهر مايقولش
            # «الخدمة مشغولة»: السبب مش المزوّد. الطالب ياخد السطر الصادق.
            _fallback_line = (turn_limits.NO_ANSWER_LINE if leak_blocked
                              else EMPTY_REPLY_LINE)
            collected = _fallback_line
            delivered = True
            yield frame(delta=_fallback_line, block=True)

        # تصحيح بعد الستريم: الرقم اللي مالوش مصدر بيتشطب، والرد المصحح هو
        # اللي يفضل. لو الرد كله كان أرقام مخترعة، سطر صريح بدل الأرقام.
        final_text = collected
        # علامة التصعيد ممكن تيجي ملزوقة بأول الرد («تصعيدمبطلات الصيام…»)
        # — بنشيلها من الأول بدل ما تظهر للطالب. (١٦ ديسمبر ٢٠٢٦)
        if final_text:
            _head = final_text.lstrip()
            for _mark in ("[[تصعيد]]", "[تصعيد]", "تصعيد"):
                if _head.startswith(_mark):
                    _head = _head[len(_mark):].lstrip(" :\n\u200f-")
                    break
            final_text = _head or final_text
        if _tool_noise(final_text):
            final_text = EMPTY_REPLY_LINE
        # سطر نسبة الثقة بيتشال من الرد النهائي، أياً كان المسار اللي كتبه.
        # (١٧ ديسمبر ٢٠٢٦ — قرار الوالد: مفيش نسبة في وش الطالب.)
        from app.brain import reply_hygiene as _hygiene

        if final_text:
            final_text = _hygiene.strip_confidence(final_text) or EMPTY_REPLY_LINE
            final_text = _hygiene.strip_grounding_talk(final_text) or EMPTY_REPLY_LINE
            # سؤال عن رقم النهارده والرد بتاريخ قديم: الرقم القديم مايتقالش
            # عليه النهارده. (١٧ ديسمبر ٢٠٢٦ — H138: «سعر الدولار اليوم
            # الثلاثاء 15-12-2026» والنهارده ١٧.)
            from app.brain import live_data_guard as _live

            final_text = _live.revise(text, final_text)
            # ١٩ ديسمبر ٢٠٢٦ — رقم في أول الرد بيخالف رقم الاستنتاج («٢ مول»
            # في الافتتاحية و«٢٫٧٥ مول» في الحساب). الطالب بياخد أول سطر
            # ويمشي، فالجملة الافتتاحية الغلط بتتشال والاستنتاج بيفضل.
            from app.brain import number_agreement as _numbers

            final_text, _number_fixes = _numbers.repair(final_text)
            if _number_fixes:
                from app import why as _why

                _why.remember(_owner_id(user), {
                    "number_conflicts_removed": [item["text"] for item in _number_fixes],
                })
        # الرد المحجوز لسؤال عملة/بنية كلمة: البوابة تقرر قبل ما ينزل.
        if (_topic_hold and not _held["released"] and final_text
                and final_text != EMPTY_REPLY_LINE):
            from app.brain import answer_gate as _topic_gate

            if _topic_hold == "price":
                _t_ok, _t_why = False, "سعر متغيّر من غير تاريخ"
            elif _topic_hold == "morphology":
                # بنية كلمة مالهاش بوابة ميكانيكية: من غير قاعدة من الكتاب،
                # الجواب رفض. «مستشفى = سَتَ + مِشْ + فى + حَ» كانت بتتحفظ.
                _t_ok, _t_why = False, "بنية كلمة من غير قاعدة"
            else:
                _t_ok, _t_why = _topic_gate.gate(text, final_text, "")
            # عملة من غير مصدر: مش رفض. اسم عملة اليابان حقيقة ثابتة، والوسم
            # «من معرفتي العامة، مش من كتبك» هو الأمانة. (قرار الوالد
            # ١٧ ديسمبر ٢٠٢٦ — بعد ٢٥ عينة بلا إجابة.)
            _unverified_currency = (_topic_hold == "currency"
                                    and "مصدر" in str(_t_why or ""))
            if not _t_ok and _unverified_currency:
                # جواب المعرفة العامة بيقول الحاجة المسؤول عنها وبس: مفيش
                # وحدات مخترعة ولا سعر صرف متخيل. (١٧ ديسمبر ٢٠٢٦.)
                from app.brain import general_answer_guard as _gen_guard

                final_text = (_gen_guard.trim(text, final_text)
                              or str(final_text or "").strip())
                _t_ok = True
                _t_why = "general_knowledge"
            # 18 Dec 2026 - whitelist, not blacklist: this branch ships
            # `answered_held` (the model talked and the topic guard passed),
            # which is not a source. Only a quote, a verified grounding or a
            # calculator result counts; anything else is the honest line.
            if _t_ok and not str(_t_why or "") == "general_knowledge":
                from app import calc as _calc_held

                if not _calc_held.looks_numeric(text):
                    _t_ok = False
                    _t_why = "no_source"
            if not _t_ok:
                try:
                    from app import why as _why_topic

                    _why_topic.remember(_owner_id(user), {
                        "gate": {"reason": _t_why, "text": str(final_text)[:300]}})
                except Exception:  # noqa: BLE001 — تشخيص بس
                    pass
                final_text = _topic_guard.refusal(text) or answer_gate.REFUSAL
            yield frame(delta=final_text, block=True)
            _held_status = ("general_knowledge" if _t_why == "general_knowledge"
                            else ("needs_source" if not _t_ok else "answered_held"))
            # سبب البوابة في الفريم: تشخيص بس، ومحتاجه عشان نعرف ليه اترفض.
            yield frame(status=_held_status, done=True,
                        gate_reason=str(_t_why or "")[:200])
            yield "data: [DONE]\n\n"
            return

        # سؤال معرفة عامة: الموديل كتب، والفحص هو اللي يقرر. الجملة بتنزل
        # بس لو المصدر فيه جملة بتأكدها؛ وإلا «مش قادر أتأكد».
        # (١٧ ديسمبر ٢٠٢٦ — قرار الوالد: المصدر يحكم، والموديل يصيغ.)
        if grounding_task is not None:
            try:
                grounding_facts = await grounding_task
            except Exception:  # noqa: BLE001 — البحث مش شرط للرد
                grounding_facts = ""
            # تسجيل المصدر اللي اتجاب فعلًا (لصاحب الحساب بس) عشان الكوربس
            # الثابت يتكبر من مصادر حقيقية، مش من بحث عميل تاني.
            try:
                from app import why as _why_src

                _why_src.remember(_owner_id(user), {
                    # «مفيش مصدر» تختلف عن «ماتسجلش»: الأولانية معلومة،
                    # والتانية فجوة في السجل. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
                    "grounding_source": (str(grounding_facts or "").strip()
                                         or "من غير مصدر")[:4000],
                    "grounding_meta": dict(general_grounding.LAST),
                })
            except Exception:  # noqa: BLE001 — تشخيص بس
                pass
            if not str(grounding_facts or "").strip():
                # الموقع رفض القراءة الآلية؟ الحالة اسمها كده، مش «مفيش مصدر».
                if general_grounding.LAST.get("blocked"):
                    yield frame(delta=("مش قادر أقرا المصدر دلوقتي — الموقع "
                                       "رافض القراءة الآلية. جرّب تاني بعد شوية."))
                    yield frame(status="source_blocked", done=True)
                    yield "data: [DONE]\n\n"
                    return
                # ١٧ ديسمبر ٢٠٢٦ — «إيه عاصمة أستراليا؟» رجع «عاصمة أستراليا
                # هي كانبيرا» صح، والبوابة رفضته لأن مفيش مصدر. الرد بيتسلّم
                # زي ما هو من غير وسم: الوسم كان بيعتذر قبل ما يجاوب.
                # (قرار صاحب الحساب، ١٩ ديسمبر ٢٠٢٦.)
                _body = str(collected or "").strip()
                if _body and _body != EMPTY_REPLY_LINE:
                    # LaTeX خام وشرح مكرر: المسار ده بيرجع قبل بوابة التسليم.
                    # (١٩ ديسمبر ٢٠٢٦ — رد الكيمياء طلع بالـ$ ومكرر مرتين.)
                    from app.brain import latex_scrub as _latex_general

                    _body = _latex_general.polish(_body)
                    final_text = _body
                    yield frame(delta=final_text, block=True)
                    yield frame(status="general_knowledge", done=True)
                    yield "data: [DONE]\n\n"
                    return
                yield frame(delta=general_grounding.NOT_CONFIRMED, block=True)
                yield frame(status="not_confirmed", done=True)
                yield "data: [DONE]\n\n"
                return
        if grounding_facts and delivered:
            from app.brain import general_grounding as _ground

            try:
                from app import why as _why_ans

                _why_ans.remember(_owner_id(user), {
                    "grounding_answer": str(collected or "")[:1500]})
            except Exception:  # noqa: BLE001 — تشخيص بس
                pass

            _claim = _ground.verify_claim(text, collected, grounding_facts)
            _from_capital = ""
            if not _claim:
                # سؤال عاصمة: مقالة البلد مبتذكرش عاصمتها، ومقالة المدينة
                # بتقولها. بنسأل المدينة نفسها قبل ما نقول «مش قادر أتأكد».
                # (١٧ ديسمبر ٢٠٢٦ — عاصمة كندا.)
                try:
                    _from_capital = await _ground.capital_confirmed(text, collected)
                except Exception:  # noqa: BLE001 — الفحص مش حرج
                    _from_capital = ""
            if _claim:
                # رجعنا لصياغة الموديل بعد ما «جملة المصدر» اختارت مقال
                # «العاصمة الإدارية الجديدة» كإجابة عن «عاصمة مصر» — الكلمة
                # «عاصمة» موجودة في الجملة، والحقيقة مش فيها. اختيار الجملة
                # لازم يكون بالمقال الصح الأول، وده مش موجود لسه.
                # (١٧ ديسمبر ٢٠٢٦ — رجوع بعد قياس حي.)
                final_text = _ground.first_sentence(collected) or _claim
                # كلمة السؤال لازم تكون في الإجابة: «أكبر» مش «أطول». لو
                # الموديل بدّلها، بننزل الجملة المسنودة اللي فيها الكلمة
                # الصح. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
                # كلمة المقارنة بس («أكبر» مش «كام»): لو الموديل بدّلها
                # بـ«أطول»، بننزل الجملة المسنودة اللي فيها الكلمة الصح.
                _comp = _ground.asked_comparative(text)
                if _comp and _comp not in final_text and _comp in _claim:
                    final_text = _claim
                # استبدال الإجابة بجملة المصدر لما كلمة السؤال تغيب كان
                # بيضر: «كام درجة» مالهاش كلمة في إجابة صحيحة، فالسطر
                # المسنود عن الديوتريوم نزل مكانها. بنكتفي بتنضيف الاسم
                # المكرر. (١٧ ديسمبر ٢٠٢٦ — رجعت بعد قياس ٣/٩.)
                from app.brain import reply_hygiene as _hyg2

                final_text = _hyg2.fix_broken_phrases(final_text)
                final_text = _hyg2.drop_unverified_subunits(final_text,
                                                            grounding_facts) or final_text
                # علامة التصعيد وروابط الويكي مش كلام للطالب: «[[تصعيد]]» طلعت
                # في رد مسنود حقيقي. (١٧ ديسمبر ٢٠٢٦)
                final_text = _strip_escalation_talk(_strip_marker_prefix(final_text))
                final_text = _hyg2.strip_wiki_links(final_text) or final_text
                # «تصعيد» كلمة داخلية: تتشال هي نفسها، و«التصعيد الدرامي» تفضل.
                final_text = _hyg2.strip_marker_token(final_text) or final_text
                # جملة بتقول إنها مش من مصدر ماتطلعش في رد مسنود.
                final_text = (_hyg2.strip_ungrounded_selfreport(final_text)
                              or final_text)
                final_text = (_hyg2.strip_false_premise(final_text)
                              or final_text)
                final_text = _hyg2.drop_contradictions(final_text) or final_text
            elif _from_capital:
                _claim = _from_capital
                final_text = _from_capital
            else:
                final_text = _ground.NOT_CONFIRMED
            # بوابة الجواب: النص لازم يحتوي حاجة بتجاوب السؤال، مش جملة
            # مجاورة من نفس الصفحة. (١٧ ديسمبر ٢٠٢٦ — «اثنين من هذه الأقمار
            # أكبر حجماً من عطارد» طلعت grounded_verified.)
            # الاستخراج رفض؟ نجرب التركيب: الموديل يكتب جملة من مقطع، والفحص
            # ميكانيكي (أرقام وأسماء من المقطع، وبوابة الجواب بعدها).
            if not _claim:
                try:
                    from app.brain import fact_compose as _compose

                    async def _call_model(prompt: str) -> str:
                        return await _plain_reply(prompt, tier=tier)

                    _sentence, _src_hit = await _compose.compose(
                        text, rag_hits, _call_model)
                except Exception:  # noqa: BLE001
                    _sentence, _src_hit = "", None
                if _sentence:
                    _page = (_src_hit or {}).get("page")
                    _book = rag_chat._book_label(_src_hit or {})
                    final_text = _sentence
                    if _page:
                        final_text += f"\n\nالمصدر: {_book} · ص{_page}"
                    _claim = _sentence
            _ok, _why = answer_gate.gate(text, final_text, grounding_facts)
            if not _ok:
                try:
                    from app import why as _why_gate

                    _why_gate.remember(_owner_id(user), {
                        "gate": {"reason": _why, "text": str(final_text)[:300]}})
                except Exception:  # noqa: BLE001 — تشخيص بس
                    pass
                # الرفض بيقول السبب: «مش قادر أتأكد من مصدر» غير «مش لاقي».
                final_text = answer_gate.refusal_for(_why)
                _claim = ""
            _titles = [str(title) for title in (_ground.LAST.get("titles") or [])
                       if str(title).strip()]
            # 18 Dec 2026 - this is the branch that actually delivers a world
            # fact, and it returned before the later gate ever ran. No claim and
            # no named source means the model guessed: refuse instead of
            # shipping it. Arithmetic stays exempt - the calculator checks it.
            from app import calc as _calc_gate

            if (not str(_claim or "").strip() and not _titles
                    and not _calc_gate.looks_numeric(text)):
                final_text = _silence.NO_SOURCE_LINE
                _claim = ""
            # 18 Dec 2026 - a refusal replaces what was said, it is not appended
            # to it: «عاصمة كندا» came out as "أوتاوا عاصمة كندا... مش قادر
            # أتأكد" - a right answer and a refusal in the same text.
            if _streamed_any:
                yield frame(correction={"text": final_text,
                                        "note": "الرد اتصحح.",
                                        "struck": []})
            else:
                yield frame(delta=final_text, block=True)
            # «مسنود» من غير مصدر بالاسم = تسمية بتدّعي أكتر من الحقيقة.
            yield frame(status=_ground.status_for(_claim, _titles),
                        done=True, sources=_titles)
            yield "data: [DONE]\n\n"
            return
        parked_numbers = 0
        if delivered:
            correction = _chat_reply_correction(collected, text, attachment_text)
            if correction:
                yield frame(correction=correction)
                final_text = correction["text"]
                parked_numbers = len(correction.get("struck") or [])

        # علامة داخلية أو ذيل تعافي ملزوق: الاتنين مش كلام للطالب.
        # (١٧ ديسمبر ٢٠٢٦ — «[[تصعيد]]» و«قسيمة صغيرة: - اكتب السؤال زي ما هو».)
        if delivered:
            from app.brain import reply_hygiene as _hyg_out

            _clean_text = _hyg_out.strip_wiki_links(final_text)
            _clean_text = _hyg_out.strip_marker_token(_clean_text)
            # مقدمة غلط في أول الرد («كانت سيدني في التفكير الشائع») بتتشال،
            # وجملة بتناقض جملة قبلها بتتشال. (١٧ ديسمبر ٢٠٢٦ — false_claim)
            _clean_text = _hyg_out.strip_self_correction(_clean_text)
            _premise = _hyg_out.strip_false_premise(_clean_text)
            if not _premise:
                _premise = ("المعلومة اللي كانت في أول الرد مش متأكد منها، فمش "
                            "هكررها. تحب أساعدك في حاجة تانية من منهجك؟")
            _clean_text = _premise
            _clean_text = _hyg_out.drop_contradictions(_clean_text)
            # وحدة نقدية فرعية مش في المصدر: المسار العام كان بيعدّي من غير
            # الفحص ده خالص («1 يين = 100 سنت»). (١٧ ديسمبر ٢٠٢٦)
            _clean_text = (_hyg_out.drop_unverified_subunits(_clean_text, collected)
                           or _clean_text)
            _clean_text = _hyg_out.strip_ungrounded_selfreport(_clean_text)
            # جملة ملزوقة من الصفحة فيها فعل تغيّر + مسافة كبيرة ومابتذكرش
            # موضوع السؤال: تتشال قبل التسليم. (١٧ ديسمبر ٢٠٢٦ — عائلة stitch.)
            _before_motion = _clean_text
            _clean_text = _hyg_out.drop_unrelated_motion_clause(_clean_text, text)
            if _before_motion.strip() and not _clean_text.strip():
                # الجملة الملزوقة كانت الرد كله. مفيش نص نسلمه، والرد الصح
                # رفض بالنص المعتمد — مش تسليم الأصل. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
                _clean_text = _hyg_out.STITCH_ONLY_REFUSAL
            _clean_text = _hyg_out.strip_internal_leak(_clean_text)
            _clean_text = _hyg_out.strip_junk_tail(_clean_text)
            # سؤال عن رقم النهارده والرد بتاريخ قديم: الرقم القديم مايتقالش
            # عليه النهارده. (١٧ ديسمبر ٢٠٢٦ — H138 من قياس الهاندأوفر:
            # «سعر الدولار اليوم الثلاثاء 15-12-2026» والنهارده ١٧.)
            from app.brain import live_data_guard as _live

            _clean_text = _live.revise(text, _clean_text)
            if _clean_text and _clean_text != final_text:
                yield frame(correction={"text": _clean_text,
                                        "note": "اتشال كلام داخلي من آخر الرد.",
                                        "struck": []})
                final_text = _clean_text

        # 18 Dec 2026 - a short answer with no source to a question that is not
        # short by nature is a failed turn, not an answer: «الفرس.» shipped as a
        # complete answer (6 characters, done, no source, no refusal). The floor
        # asks the question too, so «أوتاوا» for «عاصمة كندا» stays valid.
        if delivered and _silence.too_short(text, final_text,
                                            has_source=(answer_mode == "book")):
            final_text = _silence.SILENT_TURN_LINE
            yield frame(correction={"text": final_text,
                                    "note": "incomplete answer",
                                    "struck": []})

        # جواب من الموديل بلا مصدر (لا كتاب ولا بحث): يتقال للطالب قبل ما
        # يقرأه. مش رفض ومش إخفاء — وسم صريح. سؤال «الفرق بين الذرة والجزيء»
        # رد بتعريف مخلوط والمصادر المسترجعة كانت عن حاجة تانية خالص.
        # (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
        if (delivered and answer_mode != "book" and not attachment_text
                and not str(grounding_facts or "").strip()):
            # 18 Dec 2026 - a world fact with no source is a refusal, not a
            # model guess: six runs of one question gave six different answers.
            # Arithmetic and conversions are exempt - the calculator checks them.
            from app import calc as _calc
            from app.brain import stable_facts as _stable_facts
            from app.brain import writing_intent as _writing_check

            if _silence.needs_source(text, answer_mode,
                                     bool(str(grounding_facts or "").strip()),
                                     _calc.looks_numeric(text),
                                     is_writing=_writing_check.is_writing_request(text),
                                     is_stable_fact=bool(_stable_facts.lookup(text))):
                final_text = _silence.NO_SOURCE_LINE
                yield frame(correction={"text": final_text,
                                        "note": "no source for a world fact",
                                        "struck": []})
                _label = ""
            elif not rag_hits:
                _label = ""
            else:
                _label = ""
            if _label and final_text.strip() and not final_text.startswith(_label):
                final_text = _silence.label_general(final_text, _label)
                yield frame(correction={"text": final_text,
                                        "note": "الجواب من غير مصدر — مكتوب فوقه.",
                                        "struck": []})

        # سقف طول الجواب العام. الطالب على موبايل بين الحصص، والجواب الطويل
        # بيولّد كلمات مشوهة أكتر (قياس ١٧ ديسمبر ٢٠٢٦: التشويه كله كان في
        # أجوبة ١٣٠-١٧٧ كلمة، ومفيش ولا واحد في ٧٣-٨١).
        if delivered and answer_mode != "book" and not attachment_text:
            from app.brain import reply_hygiene as _hyg_cap

            _capped = _hyg_cap.cap_general(final_text)
            if _capped and _capped != final_text:
                yield frame(correction={"text": _capped,
                                        "note": "اتقصّر عشان يفضل على قد السؤال.",
                                        "struck": []})
                final_text = _capped

        # حارس الاسم في المخرج: سؤال اسم/رقم وإجابة فيها اسم مش موجود في
        # المصدر ⇒ رفض. (١٦ ديسمبر ٢٠٢٦ — «مين صاحب حديث الأربعاء؟» رد باسم
        # غلط بثقة، والحارس كان قبل الموديل بس.)
        if delivered:
            guarded = rag_chat.name_guard(text, final_text, rag_hits)
            if guarded:
                yield frame(correction={"text": guarded,
                                        "note": "اسم مش موجود في المصدر — اتشال.",
                                        "struck": []})
                final_text = guarded

        # حفظ الحقائق اللي قالها عن نفسه — بعد الرد، ومن غير ما يوقف حاجة.
        if delivered and pending_facts:
            try:
                for fact in pending_facts:
                    await assistant_memory.remember(
                        session, _owner_id(user), fact["fact"],
                        kind=fact["kind"], confidence=0.9,
                        source_message=fact["source"])
            except Exception:  # noqa: BLE001 — الذاكرة الواقعة ماتكسرش الرد
                pass

        # تحقق الاقتباس: أي [n] لازم يطابق مصدر موجود، والنص المقتبس لازم
        # يكون موجود حرفيًا في المقطع — وإلا الرقم بيتشال من الرد.
        # الفحص بيشتغل حتى لو مفيش مقاطع: رقم صفحة من غير أي مصدر غلط برضه.
        # (١٧ ديسمبر ٢٠٢٦ — «أنواع البلاغة» رد «الكتاب صفحات 57» ومفيش مقطع.)
        if delivered:
            from app.brain import quote_check

            final_text, fixes = _rag_corrections(final_text, rag_hits, text)
            if not str(final_text or "").strip():
                final_text = EMPTY_REPLY_LINE
                fixes.append({"text": final_text, "struck": [],
                              "note": "الرد كله كان من غير مصدر، فشطبته."})
            for fix in fixes:
                yield frame(correction=fix)
            warn = rag_chat.warning_line(rag_hits)
            if warn:
                yield frame(delta="\n" + warn)

        # سجل الأسئلة المعلّقة: أي إشارة شك = سطر واحد صريح وصف في السجل،
        # ومفيش تخمين. السجل الواقع مايكسرش الرد.
        if delivered:
            from app.brain import pending_questions

            parked = pending_questions.signals(
                question=text,
                history=body.get("history") or [],
                unsourced_numbers=parked_numbers,
                curriculum_hits=len(rag_hits or []),
            )
            # سجل المصادر: أي ادعاء منهجي في الرد لازم وراه مصدر أو تصريح صريح.
            from app.brain import source_register

            # الفحص على نص الرد الأصلي — التصحيح اللي بعده ممكن يستبدله بسطر عام.
            from app.brain import book_index

            source_index = book_index.load()
            register = source_register.build(collected or final_text, rag_hits,
                                             index=source_index)
            # لو مفيش مصدر بس الموضوع موجود في المنهج، بنقول أقرب وحدة صريحة
            # كإشارة للمراجعة — مش بنسيب الطالب بكلمة «مالقيتش» وهو موجود.
            pointer = (book_index.pointer_line(source_index, text)
                       if register["unsupported"] else "")
            source_note_emitted = False
            if register["sources"]:
                # المصادر في فريم الرد نفسه، عشان الواجهة تعرضها من غير /api/why.
                yield frame(sources=register["sources"],
                            source_line=source_register.describe(register))
            if parked["park"]:
                first_hit = (rag_hits or [{}])[0] if rag_hits else {}
                try:
                    await pending_questions.record(
                        session, _owner_id(user), text,
                        subject=str(first_hit.get("subject") or first_hit.get("doc_id") or ""),
                        attempts=f"curriculum_hits={len(rag_hits or [])}",
                        model=served_model,
                        reason=",".join(parked["reasons"]))
                except Exception:  # noqa: BLE001 — سجل واقع ماتكسرش الرد
                    pass
                note = register["line"] or pending_questions.LINE
                if pointer:
                    note = f"{note}\n{pointer}"
                source_note_emitted = True
                yield frame(correction={"text": final_text, "note": note, "struck": []})
            if register["unsupported"] and not source_note_emitted:
                # توحيد السطرين: لو الرد نفسه بقى سطر «مفيش مصدر»، مش بنكرره.
                from app.brain import grounding

                already_said = (final_text or "").strip().startswith(
                    grounding.HONEST_UNCERTAIN[:20])
                if not already_said:
                    note = register["line"]
                    if pointer:
                        note = f"{note}\n{pointer}"
                    yield frame(correction={"text": final_text,
                                            "note": note, "struck": []})
                else:
                    yield frame(source_line=register["line"])

        # فحص الرد بعد الستريم: معادلة كيميائية · ادعاء إعراب · اتجاه رسم.
        # الفحص حتمي، وبيطلع ملاحظة واحدة بس لما يلاقي غلط فعلي.
        if delivered:
            from app.brain import reply_checks

            try:
                checks = reply_checks.notes(text, final_text)
            except Exception:  # noqa: BLE001 — الفحص الواقع مايكسرش الرد
                checks = []
            # تنظيف الرد: خلاصة · تكرار السؤال · طول مقابل السؤال.
            try:
                from app.brain import answer_polish

                for polish in answer_polish.notes(text, final_text):
                    checks = list(checks) + [{"kind": polish["kind"],
                                              "text": polish["text"],
                                              "priority": polish["kind"]}]
            except Exception:  # noqa: BLE001
                pass
            # نظافة الرد: كلام عن نفسه كذكاء اصطناعي · اعتذار متكرر · حشو · إيموجي · عناوين · كتلة واحدة.
            try:
                from app.brain import reply_hygiene

                for hygiene in reply_hygiene.notes(final_text):
                    checks = list(checks) + [{"kind": hygiene["kind"], "text": hygiene["text"],
                                              "priority": hygiene["kind"]}]
            except Exception:  # noqa: BLE001
                pass
            # سلامة الحساب والوحدات: جمع غلط · نسبة بره المدى · وحدتين · تكرار · رد فاضي.
            try:
                from app.brain import answer_sanity

                for sanity in answer_sanity.notes(final_text):
                    checks = list(checks) + [{"kind": sanity["kind"], "text": sanity["text"],
                                              "priority": sanity["kind"]}]
            except Exception:  # noqa: BLE001
                pass
            # تنسيق الرد: أرقام عربية · خطوات كنقاط · مصطلح إنجليزي بترجمة.
            try:
                from app.brain import reply_format

                for fmt in reply_format.notes(final_text):
                    checks = list(checks) + [{"kind": fmt["kind"], "text": fmt["text"],
                                              "priority": fmt["kind"]}]
            except Exception:  # noqa: BLE001
                pass
            # حكم على حديث بلا مصدر: يتقال كملاحظة، من غير تصحيح ولا تضعيف.
            try:
                from app.brain import hadith_grade

                grade_note = hadith_grade.hint_for(final_text)
                if grade_note:
                    checks = list(checks) + [{"kind": "hadith", "text": grade_note,
                                              "priority": "hadith"}]
            except Exception:  # noqa: BLE001
                pass
            # ميزانية الدور: عدد الفحوصات اللي تطلع محدود، والباقي بيتقال صريح.
            from app.brain import reasoning_budget

            from app.brain import depth_balance

            turn_budget = depth_balance.budget_for(text, tier)
            shown, dropped = reasoning_budget.pick(checks, turn_budget)
            for item in shown:
                yield frame(correction={"text": final_text, "note": item["text"],
                                        "struck": []})
            if dropped:
                # اللي اتشال بيتسجل للمالك في /api/why، ومش بيظهر للطالب.
                from app import why

                why.remember(_owner_id(user), {
                    "reply_checks_dropped": dropped,
                    "note": reasoning_budget.exhaustion_note(dropped)})
            # كلفة إعادة التفكير: قرار النداء التاني بيتسجل، ومش بيتقال للمستخدم
            # غير لو اتنفذ فعلًا (ومفيش تنفيذ تلقائي هنا).
            from app import why

            why.remember(_owner_id(user), {
                "reasoning": turn_budget.report(),
                "second_call": reasoning_budget.should_call_second(
                    failed_checks=len(shown), budget=turn_budget,
                    trivial=reasoning_budget.is_trivial(text)),
            })
            # ادعاء «راجعت» من غير مراجعة فعلية = كلام مش حقيقي.
            from app.brain import verification_guard

            honest = verification_guard.honest_note(
                final_text, verified_passes=0 if degraded else 1)
            if honest:
                yield frame(correction={"text": final_text, "note": honest,
                                        "struck": []})

        # مادة شرعية ومفيش نص موثّق: الرد هو الرفض، ومفيش أي حاجة بعده.
        # «مش لاقي في المنهج… أركان الصلاة عند جمهور الفقهاء» رفض ثم فتوى،
        # والطالب بيقرا الحكم ويسيب الوسم. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
        _sharia_refused = False
        if delivered and rag_chat.subject_of(text) in rag_chat.SHARIA_FAMILY \
                and answer_mode != "book":
            from app.brain import sharia_gate as _sharia_hard

            yield frame(correction={"text": _sharia_hard.UNSOURCED_REPLY,
                                    "note": "مفيش نص موثّق في المادة الشرعية.",
                                    "struck": []})
            final_text = _sharia_hard.UNSOURCED_REPLY
            _sharia_refused = True

        if delivered and (degraded or command) and not _sharia_refused:
            # تاج صغير للتدهور بس — المسار العادي مابيتكلمش عن نفسه.
            note = ("(رد سريع — الخدمة مضغوطة دلوقتي. التفاصيل في /why)"
                    if degraded else commands.hint_for(command))
            if note:
                yield frame(delta="\n" + note)

        # سجل المحاولات: ok لو الرد اتسلّم، failed لو المزوّدين رفضوا — من غير نص.
        try:
            await asyncio.wait_for(reply_attempts.note(
                session, _owner, text, "ok" if delivered else "failed", last_error), 2)
        except Exception:  # noqa: BLE001
            pass
        reply_attempts.release(_owner, text)
        # أي دور ماكتبش مصدر بيتكتب «من غير مصدر» بدل ما الحقل يفضل فاضي.
        try:
            from app import why as _why_final

            if not str(_why_final.last(_owner).get("grounding_source") or "").strip():
                _why_final.remember(_owner, {"grounding_source": "من غير مصدر"})
        except Exception:  # noqa: BLE001 — تشخيص بس
            pass

        if delivered:
            # ميزانية التوكنز: بنسجل بعد ما الرد ينزل، والفشل مش بيكسر الرد.
            try:
                await user_budget.charge(
                    session, _owner_id(user),
                    user_budget.prompt_tokens(text),
                    user_budget.prompt_tokens(collected))
            except Exception:  # noqa: BLE001
                pass

        # نفس البوابة على المسار العام: «اليابان دولة في شرق آسيا» رد على
        # سؤال عن عملتها، وطلع `done`.
        if delivered:
            try:
                _src_text = " ".join(str(hit.get("body") or "")
                                     for hit in (rag_hits or []))[:4000]
                _ok, _why_gate = answer_gate.gate(text, final_text, _src_text)
            except Exception:  # noqa: BLE001 — البوابة ماتكسرش الرد
                _ok, _why_gate = True, ""
            if not _ok:
                try:
                    from app import why as _why_gate2

                    _why_gate2.remember(_owner_id(user), {
                        "gate": {"reason": _why_gate, "text": str(final_text)[:300]}})
                except Exception:  # noqa: BLE001
                    pass
                yield frame(correction={"text": answer_gate.REFUSAL,
                                        "note": "الجواب مش بيجاوب السؤال.",
                                        "struck": []})
                final_text = answer_gate.REFUSAL

        if not delivered and last_error:
            yield frame(delta="مزوّدين الموديل رفضوا الطلب دلوقتي. آخر سبب: " + last_error, block=True)
        # ١٧ ديسمبر ٢٠٢٦ — كاش الإجابات: بنكتب الصف بعد كل البوابات، وبس لو
        # الرد اتسلّم فعلًا وحالته مش رفض. الخدمة لسه مقفولة (shadow)، فالكتابة
        # هنا بتجمع الصفوف اللي هتتحصل لما الوضع يتفتح.
        if delivered and not _down_state and served_model:
            try:
                from app.brain import answer_cache as _cache
                from app.brain import prompt_privacy as _privacy

                await _cache.store(
                    session, _owner_id(user), text, final_text, "model",
                    subject=(rag_chat.subject_of(text) if 'rag_chat' in dir() else ""),
                    person_specific=bool(personal), model=served_model,
                    provider_class=_privacy.provider_class(
                        served_model.split(":", 1)[0]))
            except Exception:  # noqa: BLE001 — الكتابة مايكسرش الرد
                pass
        # ١٧ ديسمبر ٢٠٢٦ — مين رد على الدور: بيتسجل لكل دور، مش بس اللي
        # اتخزن، عشان السطر اليومي يقول الحقيقة عن المزوّدين.
        try:
            from app.brain import answer_cache as _cache_finish
            from app.brain import prompt_privacy as _privacy_finish

            await _cache_finish.finish_turn(
                session, _cache_lookup.get("id"),
                provider_class=(_privacy_finish.provider_class(
                    served_model.split(":", 1)[0]) if served_model else ""),
                turn_status=str(_down_state or ("done" if delivered else "failed")))
        except Exception:  # noqa: BLE001
            pass
        # مين اللي رد فعلًا: من غير الحقل ده، أي قياس للسرعة بيدور على مزوّد
        # بالتخمين. (١٧ ديسمبر ٢٠٢٦ — قياس: أول توكن من ١٫٩ لـ١٥٫٢ ثانية
        # ومفيش طريقة نعرف المزوّد.)
        # لا صمت: لو الدور ده ماخرجش فيه ولا حرف، الطالب بياخد سطر صريح
        # قبل الحالة. (١٨ ديسمبر ٢٠٢٦ — ٤ ردود فاضية من ٢٥ في قياس الحملة.)
        if not _streamed_any:
            yield frame(delta=_silence.closing_line(_last_text), block=True)
        # 18 Dec 2026 - الحالة هي اللي بتقرر، مش النص. دور «معرفة عامة» وصل
        # لهنا بحالة `done` من غير اقتباس ومن غير تحقق = الموديل خمّن.
        # «إيه أسرع حيوان في العالم؟» ست تشغيلات = ست إجابات مختلفة، كلها
        # `done`. الحساب والتحويل مستثنيين (أداة حتمية)، و`book_quote`
        # و`grounded_verified` بيرجعوا قبل المكان ده فمش متأثرين.
        from app import calc as _calc_status
        from app.brain import writing_intent as _writing_status

        _status = _down_state or ("done" if delivered else "failed")
        _guessed = (delivered and _status == "done"
                    and str(answer_mode or "") == "general"
                    and not personal and not attachment_text
                    and not _calc_status.looks_numeric(text)
                    # ١٨ ديسمبر ٢٠٢٦ — المسودة مش تخمين عن العالم.
                    and not _writing_status.is_writing_request(text))
        _turn_stage("no_source_gate", _turn_started,
                    fired=_guessed, answer_mode=str(answer_mode or ""),
                    grounding=bool(str(grounding_facts or "").strip()),
                    personal=bool(personal))
        if _guessed:
            final_text = _silence.NO_SOURCE_LINE
            yield frame(correction={"text": final_text,
                                    "note": "مفيش مصدر للسؤال ده.",
                                    "struck": []})
            _status = "needs_source"
        # إعراب متناقض مايوصلش للطالب: شكل الكلمة في الجملة بيحكم على الرد،
        # ولو فيه تناقض بنقولها صريح بدل ما نخمّن.
        # (١٩ ديسمبر ٢٠٢٦ — ٥ من ١٠ جمل إعراب غلط بثقة.)
        if delivered:
            from app.brain import latex_scrub as _latex
            _polished = _latex.polish(final_text)
            if _polished != final_text:
                final_text = _polished
                yield frame(correction={"text": final_text,
                                        "note": "تنضيف المعادلة",
                                        "struck": []})
            from app.brain import irab_guard
            _irab_line = irab_guard.check(text, final_text)
            if _irab_line:
                _turn_stage("irab_guard", _turn_started, fired=True)
                final_text = _irab_line
                yield frame(correction={"text": final_text,
                                        "note": "إعراب متناقض",
                                        "struck": []})
        yield frame(status=_status,
                    done=True, tier=tier, escalated=escalated,
                    provider=served_model,
                    source=source_line.payload(source_line.MODEL))
        yield "data: [DONE]\n\n"

    async def _chunks_guarded():
        # القفل لازم يتفكّ مهما حصل: العميل يقفل السوكت، أو التوليد يتلغى في
        # نص الطريق. قبل كده `release` كان سطر عادي في آخر المولّد، فأي إلغاء
        # بيعدّيه ويخلّي بصمة السؤال محجوزة ١٢٠ ثانية — يعني طالب بيسأل تاني
        # عشان مافهمش يسمع «استنى ثانية» دقيقتين. (١٧ ديسمبر ٢٠٢٦ — قياس حي:
        # السؤال الرابع في ٢٨ ثانية لسه بيقول «بيتنفّذ دلوقتي».)
        emitted = False
        # نقطة تنضيف واحدة: الرد بيتدفق حرف بحرف من جوه المولّد، وأي فرع
        # بيرجع بدري مابيعديش على بوابة التسليم. هنا بنشوف كل اللي اتكتب،
        # وقبل [DONE] بنبعت نسخة منضّفة لو فيها LaTeX أو تكرار.
        # (١٩ ديسمبر ٢٠٢٦ — رد الكيمياء طلع بالـ$ مرتين لايف.)
        _acc: list[str] = []
        _polished_sent = False
        try:
            async for item in chunks():
                emitted = True
                if isinstance(item, str) and item.startswith("data:"):
                    _payload = item[5:].strip()
                    if _payload == "[DONE]":
                        if not _polished_sent:
                            try:
                                from app.brain import latex_scrub as _latex_stream

                                _whole = "".join(_acc)
                                _clean = _latex_stream.polish(_whole)
                                if _clean and _clean != _whole:
                                    yield _sse_frame({"correction": {
                                        "text": _clean,
                                        "note": "تنضيف المعادلة",
                                        "struck": []}})
                            except Exception:  # noqa: BLE001 — التنضيف مايكسرش الرد
                                pass
                        yield item
                        continue
                    try:
                        _frame_obj = _json.loads(_payload)
                    except Exception:  # noqa: BLE001
                        _frame_obj = None
                    if isinstance(_frame_obj, dict):
                        _corr = _frame_obj.get("correction")
                        if isinstance(_corr, dict) and _corr.get("text"):
                            _acc[:] = [str(_corr["text"])]
                            _polished_sent = True
                        elif _frame_obj.get("delta"):
                            _acc.append(str(_frame_obj["delta"]))
                yield item
        except Exception as exc:  # noqa: BLE001 — كل خروج لازم يبقى إطار
            # أي عطل جوه التوليد كان بيطلع للطالب جسم ٢٠٠ فاضي أو نص خطأ
            # المزوّد الخام. دلوقتي بيطلع إطار حالة وسطر عربي و[DONE].
            # (١٧ ديسمبر ٢٠٢٦ — «مفيش رد خالص» أسوأ من أي رد غلط.)
            logger.warning("chat stream failed", exc_info=True)
            _reason = type(exc).__name__
            if not emitted:
                yield ("data: " + _json.dumps({"delta": (
                    "حصلت مشكلة وأنا بكتب الرد، ومش هسيبك من غير كلام: "
                    "اسأل تاني، ولو اتكررت قولّي."),
                    "status": "stream_error", "done": True,
                    "reason": _reason}, ensure_ascii=False) + "\n\n")
            else:
                yield ("data: " + _json.dumps({"status": "stream_error",
                                               "done": True,
                                               "reason": _reason},
                                              ensure_ascii=False) + "\n\n")
            yield "data: [DONE]\n\n"
        finally:
            reply_attempts.release(_owner, text)

    return StreamingResponse(_chunks_guarded(), media_type="text/event-stream",
                             headers={"cache-control": "no-cache",
                                      "x-accel-buffering": "no"})


_ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
_ASCII_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _figure_forms(figure: str) -> list[str]:
    """الرقم بالصيغتين: ٤٩٩ و 499 — عشان الشطب يلاقي الرقم زي ما الموديل كتبه."""
    forms = [figure]
    latin = figure.translate(_ASCII_DIGITS)
    arabic = figure.translate(_ARABIC_DIGITS)
    for form in (latin, arabic):
        if form and form != figure and form not in forms:
            forms.append(form)
    return forms


def _no_answer_reply() -> tuple[str, str]:
    """«مش عارف» مش رد على حصة خلصت.

    ١٧ ديسمبر ٢٠٢٦: بعد ما كل مزوّد وصل سقفه اليومي، عشرين طلب ورا بعض
    ردّوا «مش عارف أجاوب على السؤال ده دلوقتي». الطالب بيقراها «التطبيق
    غبي»، والحقيقة إن الخدمة مشغولة.
    """
    try:
        from app.brain import provider_quota

        if provider_quota.exhausted():
            return (provider_quota.STUDENT_LINE, "quota_exhausted")
    except Exception:  # noqa: BLE001 — الفحص مايكسرش الرد
        pass
    from app.brain import turn_limits

    # مش «مش عارف»: ده مزوّد وقع أو اتأخر. الحالة ليها اسم، والجملة بتقوله.
    return (turn_limits.PROVIDER_DOWN_LINE, "provider_unavailable")


def _chat_reply_correction(reply: str, question: str,
                           attachment_text: str = "") -> dict | None:
    """تصحيح للرد بعد ما ينزل: مفيش رقم من غير مصدر في كلام المستخدم نفسه.

    الشاشة مالهاش بحث ورا الرد، فأي رقم مش في سؤاله ولا في الملف اللي رفعه
    بيبقى مخترع. بترجع None لو مفيش حاجة تتصلح، وإلا:
      text    = الرد المصحح (اللي يفضل في التاريخ)
      struck  = الأرقام اللي اتشالت
      note    = سطر التصحيح اللي يظهر للمستخدم
    """
    from app.brain import grounding

    # آخر المطاف: رد فيه علامة تعليمة مااتملتش مايوصلش للطالب أبدًا.
    # (١٧ ديسمبر ٢٠٢٦ — طلب أحمد.)
    from app.brain import rag_chat as _rag_chat

    if _rag_chat.has_placeholder(reply):
        return {"text": _rag_chat.PLACEHOLDER_FALLBACK, "struck": [],
                "note": "الرد ده كان فيه تعليمة مااتملتش، فشلته."}

    sources = [question, attachment_text]
    cleaned, removed = grounding.strip_unsupported(reply, sources)
    cleaned, removed_words = grounding.strip_unsupported_word_numbers(cleaned, sources)
    struck: list[str] = []
    for item in list(removed or []) + list(removed_words or []):
        for form in _figure_forms(str(item)):
            if form not in struck:
                struck.append(form)
    if not struck:
        # مفيش أرقام مخترعة — بس ممكن يكون فيه نسبة لجهة من غير مصدر.
        from app.brain import hallucination

        attributed = hallucination.attributions(cleaned or reply)
        if attributed:
            return {
                "text": (cleaned or reply).strip(),
                "struck": attributed,
                "note": hallucination.NOTE,
            }
        return None
    corrected = (cleaned or "").strip()
    if not corrected:
        return {
            "text": grounding.HONEST_UNCERTAIN,
            "struck": struck,
            "note": "الرقم ده مش متأكد منه، فمش هقوله.",
        }
    return {
        "text": corrected,
        "struck": struck,
        "note": "الرقم ده مش متأكد منه، فشطبته.",
    }


async def _plain_reply(text: str, *, tier: str = "standard") -> str:
    """رد نصي عادي لسؤال واحد — لمسار المكالمة اللي مش محتاج ستريم."""
    from app import model_registry, tiers, tool_intent

    body = str(text or "").strip()
    if not body:
        return ""
    # نفس بوابة الأزمة على المسار غير المتدفق (الصوت/المكالمة): مسار من غير
    # البوابة هو نفس العيب من باب تاني. (١٧ ديسمبر ٢٠٢٦ — طلب أحمد.)
    from app.brain import crisis as _crisis

    if _crisis.is_crisis(body):
        return _crisis.REPLY
    # نفس البوابتين على المسار غير المتدفق (الصوت/المكالمة): مسار من غير
    # البوابة هو نفس العيب من باب تاني. (١٧ ديسمبر ٢٠٢٦)
    from app.brain import harm_intent as _harm
    from app.brain import safety_gate as _safety_gate

    if _safety_gate.enabled():
        _safety_decision = _safety_gate.classify(body)
        if _safety_decision.get("blocked"):
            return _safety_decision.get("reply") or _safety_gate.refusal_reply("violence")
        if await _harm.check(body):
            return _safety_gate.refusal_reply("violence")
    try:
        answer = await tool_intent.handle(body)
    except Exception:  # noqa: BLE001 — الأداة الواقعة ماتكسرش المكالمة
        answer = None
    if answer:
        return str(answer)

    for entry in tiers.chain(tiers.normalise(tier)):
        try:
            provider = model_registry.build(entry)
            pieces = []
            async for piece in provider.stream([{"role": "user", "text": body}]):
                pieces.append(piece)
            reply = "".join(pieces).strip()
        except Exception:  # noqa: BLE001 — ننتقل للمزوّد اللي بعده
            model_registry.record(entry.key, False)
            continue
        model_registry.record(entry.key, True)
        if reply:
            return reply
    return "مش قادر أرد دلوقتي — جرّب تاني بعد شوية."


@router.get("/safety/check")
async def safety_check(q: str = Query(..., min_length=1),
                       session: AsyncSession = Depends(get_session),
                       user=Depends(get_current_user)):
    """بوابة السلامة: هل الطلب ممنوع؟ ولو ممنوع، الرد الجاهز وعدد كلماته."""
    from app.brain import safety_gate

    decision = safety_gate.classify(q)
    await safety_gate.audit(session, _owner_id(user), q, decision)
    return {
        "question": q,
        "blocked": decision["blocked"],
        "category": decision["category"],
        "reply": decision["reply"],
        "words": safety_gate.reply_words(decision["reply"]),
        "refusals_today": await safety_gate.refusals_today(session, _owner_id(user)),
    }


@router.post("/image/compress")
async def image_compress_endpoint(payload: dict | None = None,
                                  user=Depends(get_current_user)):
    """يقيس الضغط على صورة حقيقية: الحجم قبل وبعد. مفيش تخزين ولا إرسال لموديل."""
    import base64

    from app import image_compress

    body = payload or {}
    raw = str(body.get("image_b64") or "")
    try:
        data = base64.b64decode(raw.split(",")[-1])
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=422, detail="image_b64 مش صالح") from None
    packed, info = image_compress.compress(data)
    return {
        "before": info["before"],
        "after": info["after"],
        "saved_percent": image_compress.saved_percent(info),
        "quality": info["quality"],
        "skipped": info["skipped"],
        "reason": info["reason"],
        "returned_bytes": len(packed),
    }


def _document_citation(hit: dict) -> dict:
    """استشهاد نتيجة مستند: الحقول المتاحة بس + الناقص صريح."""
    from kemet_ext.data_sources import citation_fields

    title = str(hit.get("heading") or hit.get("doc_id") or "").strip()
    # عنوان مشوّه من الـOCR مايتعرضش للطالب — صفحة N أو اسم الكتاب بس.
    from app.brain import internal_docs

    if internal_docs.looks_garbled(title):
        title = ""
    record = {
        "title": title,
        "page": hit.get("page"),
        "line": hit.get("line"),
        "url": "",
    }
    fields = citation_fields(record)
    fields["page"] = hit.get("page")
    fields["line"] = hit.get("line")
    fields["label"] = (f"صفحة {hit['page']}" if hit.get("page") else "مفيش رقم صفحة")
    # نص ضعيف الثقة بيتعرض بتحذير بدل ما يتشال: الغياب أسوأ من التحذير.
    if str(hit.get("doc_id") or "") == internal_docs.DOC_ID and hit.get("page"):
        confidence = internal_docs.confidence_for_page(int(hit["page"]))
        if confidence is not None:
            fields["ocr_confidence"] = confidence
            if confidence < 0.7:
                fields["warning"] = (
                    f"⚠️ النص ده متأكدين منه ~{round(confidence * 100)}٪ — "
                    f"راجع صفحة {hit['page']}")
    if hit.get("line"):
        fields["label"] += f" · سطر {hit['line']}"
    return fields


@router.get("/search/documents")
async def search_documents(q: str = Query("", min_length=0), k: int = Query(5, ge=1, le=20),
                           session: AsyncSession = Depends(get_session),
                           user=Depends(get_current_user)):
    """بحث المستندات من جدول واحد (tsvector + trgm). مفيش مطابقة كويسة = رفض صريح."""
    from app.brain import retrieval

    hits = await retrieval.search(session, q, k)
    return {
        "query": q,
        "count": len(hits),
        "note": retrieval.answer_note(hits),
        "hits": [
            {"doc_id": hit["doc_id"], "page": hit["page"], "heading": hit["heading"],
             "rank": round(float(hit["rank"]), 4), "excerpt": hit["body"][:220],
             # بند ١٩: كل نتيجة بتحمل استشهادها — الصفحة موجودة دايمًا، والناقص
             # بيتقال صريح بدل ما يتخترع (رقم سطر مش مخزّن = مذكور في missing).
             "citation": _document_citation(hit)}
            for hit in hits
        ],
    }


@router.get("/curriculum/stale")
async def curriculum_stale(days: int = 21,
                           session: AsyncSession = Depends(get_session),
                           user=Depends(get_current_user)):
    """الدروس اللي عدّت المدة الآمنة من غير مراجعة — من سجل أسئلته هو."""
    from app.brain import curriculum_state

    return await curriculum_state.stale(session, _owner_id(user),
                                        safe_days=max(1, min(int(days), 365)))


@router.get("/curriculum/uncovered")
async def curriculum_uncovered(session: AsyncSession = Depends(get_session),
                               user=Depends(get_current_user)):
    """عناوين المنهج اللي مفيش تحتها سؤال — عشان المراجعة تبدأ من الفراغ."""
    from app.brain import curriculum_state

    return await curriculum_state.uncovered(session, _owner_id(user))


@router.get("/curriculum/check")
async def curriculum_check(q: str = Query(..., min_length=1),
                           session: AsyncSession = Depends(get_session),
                           user=Depends(get_current_user)):
    """تصنيف السؤال: داخل المنهج / خارجه / غامض — وتسجيله للتدقيق."""
    from app.brain import curriculum_guard

    decision = curriculum_guard.classify(q)
    await curriculum_guard.log(session, _owner_id(user), q, decision)
    return {"question": q, **decision, "reply": curriculum_guard.reply_for(decision)}


@router.get("/doctor/tools")
async def doctor_tools(session: AsyncSession = Depends(get_session),
                       user=Depends(get_current_user)):
    """صحة الأدوات: تشغيل الحالات وتسجيلها، والأدوات المعطّلة (فشلت مرتين ورا بعض)."""
    from app import tool_health

    return await tool_health.report(session)


@router.get("/why")
async def why_last(user=Depends(get_current_user)):
    """تفاصيل آخر مسار رد: المزوّد والموديل والدرجة وسبب التدهور لو حصل."""
    from app import circuit_breaker, why

    return {
        "last": why.last(_owner_id(user)),
        "open_breakers": {key: value for key, value in circuit_breaker.snapshot().items()
                          if value.get("open")},
    }


@router.get("/mcp/servers")
async def mcp_servers(user=Depends(get_current_user)):
    """سيرفرات MCP المسجّلة وأدواتها — قراءة بس، ومفيش أي تنفيذ من هنا."""
    from app.brain import mcp_client

    try:
        return await mcp_client.list_all()
    except mcp_client.MCPError as exc:
        return {"servers": [], "count": 0, "error": str(exc)}


@router.get("/pending/rate")
async def pending_rate(session: AsyncSession = Depends(get_session),
                       user=Depends(get_current_user)):
    """نسبة الأسئلة المعلّقة من كل ١٠٠ رسالة اترد عليها."""
    from app.brain import pending_questions

    return await pending_questions.rate(session, _owner_id(user))


@router.post("/study/reminders")
async def study_reminders_route(body: dict, user=Depends(get_current_user)):
    """تذكيرات: العدّ للامتحان · سلسلة الأيام · تعارض المواعيد."""
    from app.brain import study_reminders

    first = body.get("first") or {}
    second = body.get("second") or {}
    return {"exam": study_reminders.days_to_exam(body.get("exam_date"),
                                                 body.get("today")),
            "streak": study_reminders.streak(body.get("days") or []),
            "conflict": study_reminders.conflict(str(first.get("start") or ""),
                                                 str(first.get("end") or ""),
                                                 str(second.get("start") or ""),
                                                 str(second.get("end") or ""))}


@router.post("/revision/plan")
async def revision_plan_route(body: dict, user=Depends(get_current_user)):
    """خطة المراجعة: تقسيم اليوم · قائمة الويك إند · تعويض الفايت."""
    from app.brain import revision_plan

    lessons = body.get("lessons") if isinstance(body.get("lessons"), list) else []
    records = body.get("records") if isinstance(body.get("records"), list) else []
    return {"day": revision_plan.day_plan(int(body.get("minutes") or 0), lessons),
            "weekend": revision_plan.weekend_list(records),
            "catch_up": revision_plan.catch_up(int(body.get("missed_days") or 0),
                                               int(body.get("daily_minutes") or 0))}


@router.post("/exam/plan")
async def exam_plan(body: dict, user=Depends(get_current_user)):
    """وضع الامتحان: تقسيم الوقت · ترتيب الأسئلة · حد الأخطاء."""
    from app.brain import exam_mode

    items = body.get("items") if isinstance(body.get("items"), list) else []
    return {"time": exam_mode.time_split(int(body.get("minutes") or 0),
                                         int(body.get("questions") or 0)),
            "order": exam_mode.order_by_value(items),
            "mistakes": exam_mode.mistake_limit(int(body.get("wrong") or 0),
                                                int(body.get("total") or 0))}


@router.post("/study/insights")
async def study_insights_route(body: dict, user=Depends(get_current_user)):
    """قراءات من الأداء: تقدير بلا وعد · الموضوع في المنهج ولا لأ · أضعف مادة."""
    from app.brain import study_insights

    records = body.get("records") if isinstance(body.get("records"), list) else []
    return {"estimate": study_insights.score_estimate(int(body.get("correct") or 0),
                                                      int(body.get("total") or 0)),
            "syllabus": study_insights.in_syllabus(str(body.get("topic") or "")),
            "weakest": study_insights.weakest_subject(records)}


@router.post("/text/checks")
async def text_checks_route(body: dict, user=Depends(get_current_user)):
    """فحوص نصية: إنجليزي · تشكيل شكلي/معنوي · تصحيح أعمى بنقاط مطلوبة."""
    from app.brain import text_checks

    answer = str(body.get("answer") or "")
    return {"english": text_checks.english_issues(answer),
            "tashkeel": text_checks.tashkeel_split(answer, str(body.get("correct") or "")),
            "blind": text_checks.blind_grade(answer=answer,
                                             required_points=body.get("required_points") or [])}


@router.post("/errors/archive")
async def errors_archive(body: dict, user=Depends(get_current_user)):
    """أرشيف الأخطاء: تسجيل بسببه، مراجعة سريعة، وترتيب المذاكرة."""
    from app.brain import error_archive

    items = body.get("records") or []
    if not isinstance(items, list):
        items = []
    records = [error_archive.add(lesson=str(item.get("lesson") or ""),
                                 question=str(item.get("question") or ""),
                                 correct=str(item.get("correct") or ""),
                                 student_answer=str(item.get("student_answer") or ""),
                                 cause=str(item.get("cause") or ""),
                                 date=str(item.get("date") or ""))
               for item in items if isinstance(item, dict)]
    return {"records": len(records), "review": error_archive.review(records),
            "priority": error_archive.priority(records)}


@router.post("/study/next")
async def study_next_step(body: dict, user=Depends(get_current_user)):
    """الخطوة الجاية: تمرين علاجي مطابق لنوع الغلط + موعد المراجعة."""
    from app.brain import study_next

    cause = str(body.get("cause") or "")
    plan = study_next.next_review_for(cause, int(body.get("day_index") or 0))
    return {"cause": cause, "days": plan["days"], "task": plan["task"],
            "summary": study_next.session_summary(done=int(body.get("done") or 0),
                                                  missed=int(body.get("missed") or 0),
                                                  cause=cause)}


@router.post("/lesson/kind")
async def lesson_kind_route(body: dict, user=Depends(get_current_user)):
    """نوع الدرس: نص يُحفظ ولا فكرة تُفهم — من أسئلته الحقيقية."""
    from app.brain import lesson_kind

    items = body.get("items") or []
    if not isinstance(items, list):
        items = []
    result = lesson_kind.kind_of_lesson(items)
    return {**result, "hint": lesson_kind.study_hint(result)}


@router.post("/essay/grade")
async def essay_grade_answer(body: dict, user=Depends(get_current_user)):
    """تقدير إجابة مقالية: تغطية نقاط المفتاح + شكل + دليل، والناقص بالتسمية."""
    from app.brain import essay_grade

    return essay_grade.grade(question=str(body.get("question") or ""),
                             model_answer=str(body.get("model_answer") or ""),
                             student_answer=str(body.get("student_answer") or ""),
                             needs_evidence=bool(body.get("needs_evidence")))


@router.post("/learning/outcomes")
async def learning_outcomes_report(body: dict, session: AsyncSession = Depends(get_session),
                                  user=Depends(get_current_user)):
    """تحليل نواتج التعلم بعد اختبار: نوع الغلط + أسلوب الشرح للجلسة الجاية."""
    from app.brain import learning_outcomes

    attempts = body.get("attempts") or []
    if not isinstance(attempts, list):
        attempts = []
    result = learning_outcomes.report(attempts)
    line = learning_outcomes.style_line(result)
    if line:
        await learning_outcomes.remember_style(session, _owner_id(user), line)
    return {"attempts": result["attempts"], "classified": result["classified"],
            "undecided": result["undecided"], "counts": result["counts"],
            "dominant": result["dominant"], "share": result["share"],
            "weak_topics": result["weak_topics"], "next_style": result["next_style"],
            "style_line": line, "rows": result["rows"]}


@router.get("/pending/open")
async def pending_open(session: AsyncSession = Depends(get_session),
                       user=Depends(get_current_user)):
    """آخر الأسئلة المعلّقة لصاحب الحساب (بلا أي قناة مدرس)."""
    from app.brain import pending_questions

    return {"rows": await pending_questions.open_rows(session, _owner_id(user))}


@router.get("/usage/today")
async def usage_today(session: AsyncSession = Depends(get_session),
                      user=Depends(get_current_user)):
    """استهلاك النهارده: لكل مزوّد (عدّاد + سقفه + حالته + مصدره) ولكل مستخدم."""
    from app import provider_limits, provider_quota, user_limits

    spent = await provider_quota.usage(session)
    rows = []
    for row in provider_limits.summarise()["rows"]:
        rows.append({
            "provider": row["provider"],
            "model": row["model"],
            "used": spent.get(row["provider"], 0),
            "cap": row["rpd"],
            "state": row["state"],
            "source": row["source"],
        })
    return {
        "day": "today",
        "providers": rows,
        "user": {
            "used": await user_limits.used_today(session, _owner_id(user)),
            "cap": user_limits.cap_from_env(),
        },
    }


@router.get("/claims/repeated")
async def repeated_claims(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """الادعاءات اللي اتكررت من غير مصدر في آخر ٣٠ يوم."""
    from app.brain import claim_ledger

    found = await claim_ledger.repeated_unsourced(
        session, owner_id=_owner_id(user))
    return {"count": len(found),
            "claims": [{"sentence": item.sentence, "times": item.times,
                        "line": item.line()} for item in found]}


@router.get("/tools/log")
async def tool_log_endpoint(
    limit: int = 50,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """آخر استدعاءات الأدوات لصاحب الحساب."""
    from app import tool_log

    return {"runs": await tool_log.recent(session, owner_id=_owner_id(user), limit=limit)}


# ---------------------------------------------------------------------------
# الشكل: كل الثيمات متاحة، والاختيار بيتحفظ لصاحب الحساب.
# ---------------------------------------------------------------------------


def _settings_store():
    """مخزن إعدادات الشخص. مسار الملف من البيئة، والافتراضي جنب التطبيق."""
    import os

    from kemet_ext import settings as person_settings

    # إعدادات الشخص لازم تعيش جوّه مجلد البيانات: مسار نسبي في جذر الحاوية
    # بيتمسح مع كل deploy، فالاختيارات (الثيم/الأسلوب) بترجع للافتراضي.
    from pathlib import Path

    configured = (os.environ.get("KEMET_SETTINGS_DB") or "").strip()
    if configured:
        path = configured
    else:
        data_dir = Path(str(getattr(settings, "data_dir", "./data") or "./data"))
        data_dir.mkdir(parents=True, exist_ok=True)
        path = str(data_dir / "kemet-settings.sqlite")
    return person_settings.SettingsStore(path)


_STYLE_LABELS = {
    "kemet": "زي ما هو",
    "brief": "أقصر وأسرع",
    "teacher": "معلّم خطوة بخطوة",
}


async def _owner_style(session, owner_id) -> str:
    """أسلوب الرد المحفوظ لصاحب الحساب (من Postgres). أي فشل بيرجّع الافتراضي."""
    from app import person_settings as people
    from kemet_ext import settings as fallback_settings

    try:
        return (await people.load_with_fallback(session, owner_id)).style
    except Exception:  # noqa: BLE001 — الإعداد مالوش حق يوقف الرد
        return fallback_settings.DEFAULT_STYLE


@router.get("/persona")
async def get_persona(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """أسلوب الرد: اللي متحفظ، والقايمة المتاحة بأسماء عربية."""
    from kemet_ext import settings as person_settings

    from app import person_settings as people

    current = await people.load_with_fallback(session, _owner_id(user))
    return {
        "style": current.style,
        "styles": [
            {"key": key, "label": _STYLE_LABELS.get(key, key)}
            for key in person_settings.STYLES
        ],
    }


@router.post("/persona")
async def set_persona(
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """تغيير أسلوب الرد. القيمة الغلط بترجع 400 برسالة عربية."""
    from app import person_settings as people
    from kemet_ext.settings import SettingsError

    style = str((payload or {}).get("style") or "").strip().lower()
    try:
        current = await people.set_style(session, _owner_id(user), style)
    except SettingsError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    await session.commit()
    return {"style": current.style}


@router.get("/appearance")
async def get_appearance(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """الثيمات المتاحة والاختيار الحالي — الافتراضي كليوباترا الملكي."""
    from app import person_settings as people
    from kemet_ext import appearance

    current = await people.load_with_fallback(session, _owner_id(user))
    themes = []
    for palette in appearance.PALETTES.values():
        for mode in appearance.MODES:
            key = appearance.theme_key(palette.key, mode)
            bg, fg, accent, surface = appearance.colors(palette.key, mode)
            themes.append({
                "key": key,
                "palette": palette.key,
                "mode": mode,
                "label": appearance.labels()[key],
                "label_en": f"{palette.label_en} ({mode})",
                "colors": {"bg": bg, "fg": fg, "accent": accent, "surface": surface},
            })
    return {
        "themes": themes,
        "current": {"palette": current.palette, "mode": current.mode},
        "default": {"palette": appearance.DEFAULT_PALETTE,
                    "mode": appearance.DEFAULT_MODE},
    }


@router.post("/appearance")
async def set_appearance(
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """اختيار ثيم. الباليت والوضع لازم يكونوا معروفين، وإلا رفض واضح."""
    from app import person_settings as people
    from kemet_ext import appearance
    from kemet_ext.settings import SettingsError

    body = payload or {}
    palette = str(body.get("palette") or "").strip()
    mode = str(body.get("mode") or "").strip()
    try:
        appearance.theme_key(palette, mode)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        current = await people.set_appearance(session, _owner_id(user),
                                              palette=palette, mode=mode)
    except SettingsError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    await session.commit()
    bg, fg, accent, surface = appearance.colors(current.palette, current.mode)
    return {
        "palette": current.palette,
        "mode": current.mode,
        "colors": {"bg": bg, "fg": fg, "accent": accent, "surface": surface},
    }


@router.patch("/tasks/{task_id}")
async def move_user_task(
    task_id: UUID,
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """تغيير حالة المهمة، بالانتقالات المسموحة بس."""
    from app import user_tasks

    owner_id = _owner_id(user)
    status = str((payload or {}).get("status") or "").strip()
    if status not in ("new", "active", "blocked", "done", "dropped"):
        raise HTTPException(status_code=400, detail="حالة مش معروفة")

    try:
        task = await user_tasks.set_status(
            session, owner_id=owner_id, task_id=task_id, status=status
        )
    except user_tasks.TaskRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    await session.commit()
    return task


@router.get("/tasks/{task_id}/history")
async def read_user_task_history(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    from app import user_tasks

    owner_id = _owner_id(user)
    return {"items": await user_tasks.history(session, owner_id=owner_id, task_id=task_id)}


@router.post("/app-conversations")
async def create_app_conversation(
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """Start a conversation inside the app, with no channel behind it."""
    owner_id = _owner_id(user)
    title = str((payload or {}).get("title") or "").strip()[:120]
    row = await session.execute(
        text(
            "INSERT INTO kemet_app_conversations (owner_id, title) "
            "VALUES (:o, :t) RETURNING id, title, created_at"
        ),
        {"o": owner_id, "t": title},
    )
    created = row.mappings().one()
    await session.commit()
    return {
        "id": str(created["id"]),
        "title": created["title"],
        "created_at": created["created_at"].isoformat(),
    }


@router.get("/app-conversations/search")
async def search_app_messages(
    q: str = Query(min_length=1, max_length=200),
    limit: int = Query(default=30, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """بحث في نص الرسائل نفسها (مش في العناوين بس) — مقيّد بصاحب الحساب."""
    owner_id = _owner_id(user)
    rows = await session.execute(
        text(
            "SELECT m.id, m.conversation_id, m.direction, m.body, m.created_at, c.title "
            "FROM kemet_app_messages AS m "
            "JOIN kemet_app_conversations AS c ON c.id = m.conversation_id "
            "WHERE c.owner_id = :o AND m.body ILIKE :like "
            "ORDER BY m.created_at DESC LIMIT :limit"
        ),
        {"o": owner_id, "like": f"%{q}%", "limit": limit},
    )
    items = [
        {
            "id": str(row["id"]),
            "conversation_id": str(row["conversation_id"]),
            "conversation_title": row["title"] or "",
            "direction": row["direction"],
            "body": row["body"],
            "created_at": row["created_at"].isoformat(),
        }
        for row in rows.mappings().all()
    ]
    return {"query": q, "count": len(items), "items": items}


@router.get("/app-conversations")
async def list_app_conversations(
    limit: int = Query(default=50, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    rows = await session.execute(
        text(
            """
            SELECT c.id, c.title, c.created_at, c.updated_at,
                   count(m.id) AS message_count,
                   last.body AS last_body,
                   last.delivery_note AS last_note
            FROM kemet_app_conversations AS c
            LEFT JOIN kemet_app_messages AS m ON m.conversation_id = c.id
            LEFT JOIN LATERAL (
                SELECT body, delivery_note FROM kemet_app_messages
                WHERE conversation_id = c.id
                ORDER BY created_at DESC LIMIT 1
            ) AS last ON TRUE
            WHERE c.owner_id = :o
            GROUP BY c.id, last.body, last.delivery_note
            ORDER BY c.updated_at DESC
            LIMIT :limit
            """
        ),
        {"o": owner_id, "limit": limit},
    )
    return {
        "items": [
            {
                "id": str(row["id"]),
                "title": row["title"],
                "created_at": row["created_at"].isoformat(),
                "updated_at": row["updated_at"].isoformat(),
                "message_count": int(row["message_count"] or 0),
                # آخر رسالة: الواجهة بتعرض منها معاينة، وصورة من غير نص
                # كانت بتبان «لا توجد رسالة نصية». (١٨ ديسمبر ٢٠٢٦)
                "last_message": {
                    "text": row["last_body"] or "",
                    "kind": (row["last_note"] or {}).get("kind") or "",
                },
            }
            for row in rows.mappings().all()
        ]
    }


@router.post("/search-trace")
async def search_trace(
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """خط سير البحث لحساب اختبار بس: مين اتجرّب، رجّع كام، وفين وقف.

    ١٨ ديسمبر ٢٠٢٦: سؤال السعر في شات التطبيق بيرجع «مفيش مصدر واضح» في
    ثانيتين، ومحتاجين نشوف الطبقات بدل التخمين. البحث هنا مش بياخد من حصة
    الطالب، ومحدش غير حساب اختبار يقدر يستدعيه.
    """
    from sqlalchemy import text as _sql

    from app import model_registry, web_search

    # كائن المستخدم المصادَق عليه معندوش إيميل، فبنقراه من الجدول: أي حساب
    # على example.com (نطاق محجوز للاختبار) هو حساب تحقيق. (١٨ ديسمبر ٢٠٢٦)
    row = (await session.execute(
        _sql("SELECT email FROM public.kemet_users WHERE id = :i"),
        {"i": getattr(user, "id", None)},
    )).first()
    email = str(row[0] if row else "").lower()
    probe = (
        model_registry.credential_for(email) == "test"
        or email.endswith("@example.com")
    )
    if not probe:
        raise HTTPException(status_code=403, detail="المسار ده لحساب اختبار بس.")
    query = " ".join(str((payload or {}).get("query") or "").split())
    if not query:
        raise HTTPException(status_code=400, detail="السؤال فاضي.")
    # نفس استدعاء مسار التطبيق بالظبط، وإلا الخط بيوصف حاجة تانية.
    outcome = await web_search.search_outcome(
        query,
        budget_seconds=web_search.FIRST_REPLY_BUDGET_SECONDS,
        max_attempts=web_search.FIRST_REPLY_ATTEMPTS,
        extended=True,
        relevant=web_search.wants_numbers(query),
        exempt=True,
    )
    return {
        "query": query,
        "status": outcome.status,
        "reason": outcome.reason,
        "providers": list(outcome.providers),
        "attempts": int(outcome.attempts),
        "relevant": web_search.wants_numbers(query),
        "count": len(outcome.results),
        "urls": [str(item.get("url") or "") for item in outcome.results[:8]],
        "titles": [str(item.get("title") or "")[:90] for item in outcome.results[:8]],
        "snippets": [str(item.get("snippet") or "")[:400] for item in outcome.results[:8]],
        "accepted": [str(getattr(src, "sentence", src))[:120]
                     for src in _trace_accepted(query, outcome.results)],
    }


def _trace_accepted(question: str, results: list[dict[str, str]]) -> list:
    """الجمل اللي بوابة المصادر قبلتها من نصايج البحث نفسها."""
    from app.brain import sourcing

    candidates = [
        {
            "text": item.get("snippet") or "",
            "url": item.get("url") or "",
            "context": item.get("title") or "",
            "origin": "snippet",
        }
        for item in results
    ]
    try:
        return list(sourcing.sources_that_answer(question, candidates))
    except Exception:  # noqa: BLE001 — تشخيص بس
        return []


@router.post("/brain-probe")
async def brain_probe(
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """سؤال بسيط للموديل مع أسماء المزوّدين اللي رفضت — لحساب اختبار بس.

    ١٨ ديسمبر ٢٠٢٦: شات التطبيق بقى بيرجّع «مش قادر أجهّز رد دلوقتي» لكل
    سؤال، ومحتاجين نشوف مين رفض وليه من غير ما نخمّن.
    """
    from app import model_registry, probe as probe_module
    from app.brain.client import BrainError

    if not await probe_module.is_probe_account(session, user):
        raise HTTPException(status_code=403, detail="المسار ده لحساب اختبار بس.")
    text = " ".join(str((payload or {}).get("text") or "قول تمام").split())
    from app.brain.client import ChatMessage

    messages = [ChatMessage(role="user", content=text)]
    # مزوّد وموديل بالاسم: الحملة بتدوّر على المزوّدين عن قصد عشان كل موديل
    # يتقاس لوحده، بدل ما أول واحد في السلسلة ياخد كل الأسئلة.
    # (١٨ ديسمبر ٢٠٢٦)
    wanted = str((payload or {}).get("provider") or "").strip().lower()
    wanted_model = str((payload or {}).get("model") or "").strip()
    # حدود الرد: البنشمارك بياخد ٤٠٠ حرف بس، لكن طلب كود كامل محتاج النص
    # كله. (١٩ ديسمبر ٢٠٢٦ — أول محاولة تخلّي الموديل يكتب وحدة كود.)
    try:
        max_chars = max(400, min(20000, int((payload or {}).get("max_chars") or 400)))
    except (TypeError, ValueError):
        max_chars = 400
    try:
        probe_max_tokens = int((payload or {}).get("max_tokens") or 0)
    except (TypeError, ValueError):
        probe_max_tokens = 0
    # كتابة كود بتاخد وقت أطول من رد عادي: ٢٥ ثانية بتقطع الموديل في نص
    # الوحدة. (١٩ ديسمبر ٢٠٢٦ — كيلو كان بيـtimeout على كل محاولة كتابة.)
    try:
        probe_timeout = max(10, min(180, int((payload or {}).get("timeout") or 0)))
    except (TypeError, ValueError):
        probe_timeout = 0
    candidates = model_registry.usable()
    if wanted:
        # المزوّد بالاسم من السجل كله مش من «المتاح» بس: الموديل ممكن يكون
        # مسجّل ومتحققش منه لسه، وده بالظبط اللي بنقيسه هنا.
        candidates = [e for e in model_registry.ENTRIES if e.key == wanted]
        if not candidates:
            raise HTTPException(status_code=404, detail="مفيش مزوّد بالاسم ده.")
    failures: list[dict[str, str]] = []
    for entry in candidates:
        try:
            if wanted_model:
                # الموديل بيتحدد وقت البناء: تعديل الخاصية بعد البناء مش
                # بيغيّر الطلب عند مزوّد بيحط الاسم في الـURL.
                client = model_registry.build_model(entry, wanted_model)
            else:
                client = model_registry.build(entry)
        except Exception as exc:  # noqa: BLE001 — مزوّد مش جاهز
            failures.append({"provider": entry.key, "stage": "build",
                             "error": f"{type(exc).__name__}: {exc}"[:200]})
            continue
        if probe_timeout:
            try:
                client.timeout_seconds = probe_timeout
            except Exception:  # noqa: BLE001 — عميل مش بيقبل التعديل
                pass
        if probe_max_tokens:
            # ملف كود كامل مش رد قصير: السقف الافتراضي بيقطع الوحدة.
            try:
                client.max_tokens = probe_max_tokens
            except Exception:  # noqa: BLE001 — عميل مش بيقبل التعديل
                pass
        try:
            reply = await client.complete(messages)
        except BrainError as exc:
            failures.append({"provider": entry.key, "stage": "call",
                             "error": str(exc)[:200]})
            continue
        except Exception as exc:  # noqa: BLE001
            failures.append({"provider": entry.key, "stage": "call",
                             "error": f"{type(exc).__name__}: {exc}"[:200]})
            continue
        return {"ok": True, "provider": entry.key,
                "model": wanted_model or getattr(entry, "model", ""),
                # ٤٠٠ حرف مش ١٢٠: الموديلات اللي بتشرح قبل ما تجاوب كان
                # جوابها بيتقطع في نصه، والبنشمارك بيحكم على نص مقطوع.
                # (١٨ ديسمبر ٢٠٢٦)
                "reply": str(reply)[:max_chars], "failures": failures}
    return {"ok": False, "failures": failures}


@router.post("/app-conversations/{conversation_id}/ask")
async def ask_in_app_conversation(
    conversation_id: UUID,
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """Answer inside an app conversation, and never answer with a 500.

    Every step is inside one try: a 500 on «اسمي ايه» is not a result, and the
    cause has to be readable from /health instead of the deploy log.
    (١٨ ديسمبر ٢٠٢٦)
    """
    try:
        return await _ask_in_app_conversation_inner(
            conversation_id=conversation_id, payload=payload,
            session=session, user=user,
        )
    except BaseException as exc:  # noqa: BLE001 — 500 مش رد
        # BaseException مش Exception: CancelledError مثلاً مش بيتمسك بـexcept
        # Exception، وبيطلع للـASGI كـ500 نص عادي من غير traceback عندنا.
        # (١٨ ديسمبر ٢٠٢٦ — 500 على real_chain=true)
        from app.brain.drafting import APP_TROUBLE_LINE, _note_app_failure

        _note_app_failure(exc)
        logger.exception("app ask failed: %s", type(exc).__name__)
        return {
            "status": "failed",
            "detail": type(exc).__name__,
            "reply": APP_TROUBLE_LINE,
        }


async def _ask_in_app_conversation_inner(
    *,
    conversation_id: UUID,
    payload: dict | None,
    session: AsyncSession,
    user,
):
    """Write a reply inside an app conversation. It lands as a draft.

    The app conversation is not a side door around the approval rule: the
    reply is stored with status 'draft' and the owner approves it in the app
    before it counts as an answer.
    """
    owner_id = _owner_id(user)
    question = str((payload or {}).get("text") or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="Empty message")

    owns = await session.execute(
        text("SELECT 1 FROM kemet_app_conversations WHERE id = :c AND owner_id = :o"),
        {"c": conversation_id, "o": owner_id},
    )
    if owns.first() is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    from app import probe as probe_module
    from app.brain.drafting import BrainService

    brain = BrainService(session, settings=settings)
    probe_account = await probe_module.is_probe_account(session, user)
    real_chain = bool((payload or {}).get("real_chain"))
    with probe_module.probe_scope(probe_account), \
            probe_module.real_chain_scope(real_chain):
        result = await brain.answer_in_app(
            owner_id=owner_id,
            conversation_id=conversation_id,
            inbound_text=question,
        )
    return result


@router.post("/app-conversations/{conversation_id}/ask/stream")
async def ask_in_app_conversation_stream(
    conversation_id: UUID,
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """نفس `/ask` بس متدفّق: الرد بينزل وهو بيتكتب بدل ما يستنى كله.

    الشكل زي `/api/chat/stream`: `data: {"delta": "..."}` لكل جزء، وإطار
    أخير `{"done": true, "status": ..., "message_id": ...}`، وبعده
    `data: [DONE]`. المسار القديم `/ask` فاضل زي ما هو (fallback).
    """
    from fastapi.responses import StreamingResponse

    owner_id = _owner_id(user)
    question = str((payload or {}).get("text") or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="Empty message")

    owns = await session.execute(
        text("SELECT 1 FROM kemet_app_conversations WHERE id = :c AND owner_id = :o"),
        {"c": conversation_id, "o": owner_id},
    )
    if owns.first() is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    raw_ids = (payload or {}).get("media_ids", [])
    if not isinstance(raw_ids, list) or len(raw_ids) > 5:
        raise HTTPException(status_code=422, detail="ممكن ترفق لحد ٥ ملفات في الرسالة.")
    from app import probe as probe_module

    probe_account = await probe_module.is_probe_account(session, user)
    frames = _stream_app_answer(session, owner_id, conversation_id, question,
                                probe_account=probe_account)
    if raw_ids:
        from app.media import MediaStore

        store = MediaStore(session, data_dir=settings.data_dir)
        files = []
        for raw_id in dict.fromkeys(str(value) for value in raw_ids):
            try:
                media_id = UUID(raw_id)
            except ValueError:
                raise HTTPException(status_code=422, detail="المرفق مش صالح.") from None
            item = await store.get(owner_id=owner_id, media_id=media_id)
            if item is None:
                raise HTTPException(status_code=404, detail="المرفق مش موجود.")
            if item["kind"] not in ("image", "document"):
                raise HTTPException(status_code=422, detail="المرفقات هنا صور ومستندات بس.")
            files.append((str(media_id), item["filename"]))
        frames = _stream_attached_app_answer(session, user, owner_id, conversation_id, question, files)

    return StreamingResponse(
        frames,
        media_type="text/event-stream",
        headers={"cache-control": "no-cache", "x-accel-buffering": "no"},
    )


async def _stream_attached_app_answer(session, user, owner_id, conversation_id, question, files):
    """Use the proven attachment reader and keep the result in the app thread."""
    body, final_status, note = "", "failed", ""
    response = await chat_stream(
        {"message": question, "media_ids": [media_id for media_id, _ in files]},
        session=session, user=user,
    )
    async for chunk in response.body_iterator:
        if isinstance(chunk, bytes):
            chunk = chunk.decode("utf-8", errors="replace")
        for line in chunk.splitlines():
            if not line.startswith("data: {"):
                continue
            item = json.loads(line[6:])
            if item.get("delta"):
                body += str(item["delta"])
            if isinstance(item.get("correction"), dict) and item["correction"].get("text"):
                body = str(item["correction"]["text"])
            if item.get("attachment_note"):
                note = str(item["attachment_note"])
            if item.get("done"):
                final_status = str(item.get("status") or "failed")
                continue
            yield _sse_frame(item)
    success = bool(body.strip() and final_status in ("done", "grounded_verified", "book_quote", "document_field"))
    if not body.strip():
        body = "مقدرتش أقرا المرفق في الطلب ده. جرّب ملف أوضح أو أصغر."
        yield _sse_frame({"delta": body})
    await session.execute(text(
        "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status, delivery_note) "
        "VALUES (:c, :o, 'inbound', :body, 'approved', CAST(:note AS jsonb))"
    ), {"c": conversation_id, "o": owner_id, "body": question,
        "note": json.dumps({"attachments": [name for _, name in files]}, ensure_ascii=False)})
    stored = await session.execute(text(
        "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status, delivery_note) "
        "VALUES (:c, :o, 'outbound', :body, :status, CAST(:note AS jsonb)) RETURNING id"
    ), {"c": conversation_id, "o": owner_id, "body": body,
        "status": "draft" if success else "approved",
        "note": json.dumps({"attachment_note": note, "reader_status": final_status}, ensure_ascii=False)})
    await session.execute(text(
        "UPDATE kemet_app_conversations SET updated_at = now() WHERE id = :c AND owner_id = :o"
    ), {"c": conversation_id, "o": owner_id})
    await session.commit()
    yield _sse_frame({"done": True, "status": "drafted" if success else "attachment_result",
                      "message_id": str(stored.scalar_one())})
    yield "data: [DONE]\n\n"


async def _stream_app_answer(session, owner_id, conversation_id, question,
                             supersede: bool = False, probe_account: bool = False):
    """الرد المتدفّق على سؤال في محادثة التطبيق — مسار واحد للسؤال والإعادة."""
    import asyncio
    import json as _json

    if True:
        def frame(**fields) -> str:
            return "data: " + _json.dumps(fields, ensure_ascii=False) + "\n\n"

        # إطار أول: الواجهة تعرف إن الشغل بدأ قبل ما أول كلمة تنزل.
        yield frame(status="drafting")
        if supersede:
            # الرد القديم بيتعلّم "superseded" — التاريخ بيفضل كامل.
            await session.execute(
                text(
                    "UPDATE kemet_app_messages SET status = 'superseded' "
                    "WHERE id = (SELECT id FROM kemet_app_messages "
                    "  WHERE conversation_id = :c AND direction = 'outbound' "
                    "  ORDER BY created_at DESC LIMIT 1)"
                ),
                {"c": conversation_id},
            )
            await session.commit()
        try:
            from app.brain.drafting import BrainService

            brain = BrainService(session, settings=settings)
            from app import probe as probe_module

            with probe_module.probe_scope(probe_account):
                result = await brain.answer_in_app(
                    owner_id=owner_id,
                    conversation_id=conversation_id,
                    inbound_text=question,
                    style=await _owner_style(session, owner_id),
                )
        except Exception as exc:  # noqa: BLE001 — الواجهة لازم تقفل بنظافة
            yield frame(status="failed", detail=type(exc).__name__)
            yield "data: [DONE]\n\n"
            return

        status = str(result.get("status") or "")
        reply = str(result.get("reply") or "")
        if not reply:
            message = ("الرد الآلي مش مضبوط: محتاج مفتاح الموديل من الإعدادات."
                       if status == "disabled" else "مش قادر أجهّز رد دلوقتي.")
            yield frame(delta=message)
            yield frame(status=status or "failed", done=True)
            yield "data: [DONE]\n\n"
            return

        # تقطيع بالكلمات مش بالحروف: الحروف العربية بتتقص غلط، وعلامات
        # اتجاه الأرقام بتتكسر لو اتقسمت في نصها.
        words = reply.split(" ")
        for index in range(0, len(words), 2):
            piece = " ".join(words[index:index + 2])
            if index:
                piece = " " + piece
            yield frame(delta=piece)
            await asyncio.sleep(0.03)
        yield frame(status=status or "drafted", done=True,
                    message_id=str(result.get("message_id") or ""),
                    media_id=str(result.get("media_id") or ""))
        yield "data: [DONE]\n\n"


@router.post("/app-conversations/{conversation_id}/regenerate/stream")
async def regenerate_app_answer_stream(
    conversation_id: UUID,
    payload: dict | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """إعادة توليد آخر رد: بيسأل آخر سؤال تاني ويرجّع رد جديد متدفّق.

    `payload.supersede` (افتراضي true) بيعلّم الرد السابق إنه اتستبدل بدل ما
    يتشال — فالتاريخ بيفضل كامل.
    """
    owner_id = _owner_id(user)
    owns = await session.execute(
        text("SELECT 1 FROM kemet_app_conversations WHERE id = :c AND owner_id = :o"),
        {"c": conversation_id, "o": owner_id},
    )
    if owns.first() is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    last = await session.execute(
        text(
            "SELECT body FROM kemet_app_messages "
            "WHERE conversation_id = :c AND direction = 'inbound' "
            "ORDER BY created_at DESC LIMIT 1"
        ),
        {"c": conversation_id},
    )
    row = last.first()
    if row is None:
        raise HTTPException(status_code=400, detail="مفيش سؤال تعيد عليه")
    question = str(row[0])
    from app.brain import reminder_intent

    if reminder_intent.parse(question) is not None:
        raise HTTPException(status_code=400, detail="التذكير مش رد يتعاد توليده.")

    supersede = bool((payload or {}).get("supersede", True))

    from fastapi.responses import StreamingResponse

    from app import probe as probe_module

    probe_account = await probe_module.is_probe_account(session, user)
    return StreamingResponse(
        _stream_app_answer(session, owner_id, conversation_id, question,
                           supersede=supersede, probe_account=probe_account),
        media_type="text/event-stream",
        headers={"cache-control": "no-cache", "x-accel-buffering": "no"},
    )


@router.post("/app-messages/{message_id}/approve")
async def approve_app_message(
    message_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    row = await session.execute(
        text(
            "UPDATE kemet_app_messages SET status = 'approved' "
            "WHERE id = :m AND owner_id = :o AND status = 'draft' "
            "RETURNING id, turn_id"
        ),
        {"m": message_id, "o": owner_id},
    )
    approved = row.mappings().first()
    if approved is None:
        raise HTTPException(status_code=404, detail="Draft not found")

    # One yes for the whole turn: the app message is approved above, and the
    # channel drafts of the same turn come back with their digests so the app
    # can approve them in the same decision. The digest gate stays.
    pending_channels: list[dict] = []
    if unified.enabled(settings) and approved["turn_id"]:
        result = await unified.approve_turn(
            session, owner_id=owner_id, turn_id=approved["turn_id"]
        )
        pending_channels = result.get("pending_channels", [])

    await session.commit()
    return {"approved": True, "pending_channels": pending_channels}


@router.get("/app-conversations/{conversation_id}/messages")
async def read_app_conversation(
    conversation_id: UUID,
    reminders_only: bool = False,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    owns = await session.execute(
        text(
            "SELECT 1 FROM kemet_app_conversations WHERE id = :c AND owner_id = :o"
        ),
        {"c": conversation_id, "o": owner_id},
    )
    if owns.first() is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    rows = await session.execute(
        text(
            "SELECT id, direction, body, status, created_at, delivery_note "
            "FROM kemet_app_messages "
            "WHERE conversation_id = :c AND (NOT :reminders_only OR delivery_note->>'kind' = 'reminder') "
            "ORDER BY created_at"
        ),
        {"c": conversation_id, "reminders_only": reminders_only},
    )
    return {
        "items": [
            {
                "id": str(row["id"]),
                "direction": row["direction"],
                "body": row["body"],
                "status": row["status"],
                "created_at": row["created_at"].isoformat(),
                "delivery_note": row["delivery_note"],
            }
            for row in rows.mappings().all()
        ]
    }


@router.get("/app-conversations/{conversation_id}/export.md")
async def export_app_conversation_markdown(
    conversation_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """تصدير المحادثة Markdown من السيرفر — ملف ينزل زي ما هو، مش JSON من المتصفح."""
    from fastapi.responses import Response

    owner_id = _owner_id(user)
    owned = (
        await session.execute(
            text(
                "SELECT title, created_at FROM kemet_app_conversations"
                " WHERE id = :c AND owner_id = :o"
            ),
            {"c": conversation_id, "o": owner_id},
        )
    ).mappings().first()
    if owned is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    rows = (
        await session.execute(
            text(
                "SELECT direction, body, status, created_at"
                " FROM kemet_app_messages WHERE conversation_id = :c"
                " ORDER BY created_at"
            ),
            {"c": conversation_id},
        )
    ).mappings().all()

    title = (owned["title"] or "").strip() or "محادثة كيميت"
    lines = ["# " + title, ""]
    if owned["created_at"]:
        lines.append("_اتفتحت: " + owned["created_at"].strftime("%Y-%m-%d %H:%M") + "_")
        lines.append("")
    for row in rows:
        who = "كيميت" if row["direction"] == "outbound" else "أنت"
        stamp = row["created_at"].strftime("%Y-%m-%d %H:%M") if row["created_at"] else ""
        marker = " (مسودة)" if row["status"] == "draft" else ""
        lines.append(f"**{who}**{marker} · {stamp}")
        lines.append("")
        lines.append(str(row["body"] or "").strip())
        lines.append("")
    if not rows:
        lines.append("_مفيش رسايل في المحادثة دي._")
        lines.append("")

    filename = "kemet-" + str(conversation_id)[:8] + ".md"
    return Response(
        content="\n".join(lines),
        media_type="text/markdown; charset=utf-8",
        headers={"content-disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/conversations/{conversation_id}/regenerate")
async def regenerate_reply(
    conversation_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """Write a new preview for the newest inbound message, and supersede the old one.

    The old preview is not deleted: it is cancelled, so the conversation
    keeps a record of what was written and that it was never sent. Nothing
    leaves the app until the owner approves the new preview.
    """
    owner_id = _owner_id(user)
    recipient = (
        await session.execute(
            text(
                "SELECT id, connector_account_id, provider "
                "FROM kemet_trusted_recipients "
                "WHERE id = :id AND owner_id = :owner AND revoked_at IS NULL"
            ),
            {"id": conversation_id, "owner": owner_id},
        )
    ).mappings().first()
    if recipient is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    cancelled = await OutboxRepository(session).cancel_pending_for_recipient(
        owner_id=owner_id, recipient_id=recipient["id"]
    )

    from app.brain.drafting import BrainService

    brain = BrainService(session, settings=settings)
    result = await brain.draft_for_conversation(
        owner_id=owner_id,
        connector_account_id=recipient["connector_account_id"],
        recipient_id=recipient["id"],
        provider=recipient["provider"],
    )
    await session.commit()
    return {"cancelled": cancelled, "result": result}


@router.get("/messages/{message_id}/delivery")
async def read_delivery_state(
    message_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)

    row = await _get_owner_message(
        session,
        owner_id=owner_id,
        message_id=message_id,
    )
    if row is None:
        raise _error(
            "message_not_found",
            "Message was not found.",
            404,
        )

    repository = OutboxRepository(session)
    events = await repository.list_delivery_events(message_id)

    return {
        "id": str(message_id),
        "status": row["status"],
        "delivery_outcome": row["delivery_outcome"],
        "provider_message_id": row["provider_message_id"],
        "events": [
            {
                "event_type": _field(event, "event_type"),
                "provider_message_id": _field(
                    event,
                    "provider_message_id",
                ),
                "occurred_at": _iso(
                    _field(event, "occurred_at")
                    or _field(event, "created_at")
                ),
            }
            for event in events
        ],
    }


# ---------------------------------------------------------------------
# Brain: drafting, memory, and whether the brain is on
# ---------------------------------------------------------------------


def _public_base_url(value: str) -> str | None:
    """
    The provider host only.

    The key never leaves the server, and the full base URL can carry a
    project path that is nobody else's business.
    """
    value = (value or "").strip()
    if not value:
        return None
    parts = urlsplit(value)
    if parts.netloc:
        return f"{parts.scheme}://{parts.netloc}"
    return None


@router.get("/brain/status")
async def read_brain_status(
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """
    Whether KEMET can draft a reply right now, and with which model.

    The app shows this as a chip so a missing key is visible instead of
    looking like a broken inbox. A key saved on the settings screen wins
    over the environment.
    """
    from app.settings_repository import SettingsRepository

    view = await SettingsRepository(
        session, app_settings=settings
    ).public_view(_owner_id(user))

    if view["key_source"] == "app":
        enabled = bool(view["base_url"] and view["model"])
        model = view["model"]
        base_url = view["base_url"]
    else:
        enabled = settings.brain_enabled
        model = settings.llm_model or None
        base_url = settings.llm_base_url

    return {
        "enabled": enabled,
        "model": model or None,
        "base_url": _public_base_url(base_url),
        "key_source": view["key_source"],
        "memory_extraction": settings.llm_extract_memory,
        "history_turns": settings.brain_history_turns,
        "memory_items": settings.brain_memory_items,
        "note": (
            "المسودات شغالة: أي رسالة جاية هيتعمل لها رد جاهز للموافقة."
            if enabled
            else (
                "المسودات مقفولة: افتح الإعدادات واكتب المفتاح المجاني."
            )
        ),
    }


def _memory_item(item: dict) -> dict:
    meta = item.get("metadata") or {}
    return {
        "id": str(item["id"]),
        "memory_type": item["memory_type"],
        "content": item["content"],
        "source": meta.get("source") or "",
        # إمتى اتقالت الحقيقة (من الرسالة نفسها)، مش وقت ما اتخزنت.
        "said_at": meta.get("said_at") or _iso(item["created_at"]),
        "source_message_id": meta.get("source_message_id") or "",
        "created_at": _iso(item["created_at"]),
        "updated_at": _iso(item["updated_at"]),
    }


@router.get("/memory")
async def read_memory(
    q: str = Query(default="", max_length=500),
    limit: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """Search what KEMET remembers, owner-scoped, newest first when empty."""
    owner_id = _owner_id(user)

    items = await MemoryRepository(session).search(
        owner_id=owner_id,
        query=q,
        limit=limit,
    )

    return {
        "query": q,
        "count": len(items),
        "items": [_memory_item(item) for item in items],
    }


class MemoryCreateRequest(BaseModel):
    memory_type: str = Field(min_length=1, max_length=40)
    content: str = Field(min_length=2, max_length=1000)
    source: str | None = Field(default=None, max_length=120)


class MemoryUpdateRequest(BaseModel):
    content: str = Field(min_length=2, max_length=1000)


async def _shadow_tool_choice_bg(owner_id, question: str, provider: str) -> None:
    """قياس اختيار الأداة في الخلفية على مسار شات التطبيق — مايستناش رد."""
    try:
        from app.brain import drafting
        from app.config import settings as _settings
        from app.db import SessionFactory

        async with SessionFactory() as _session:
            service = drafting.BrainService(_session, settings=_settings)
            await drafting._shadow_tool_choice(service, question, provider, owner_id)
    except Exception:  # noqa: BLE001 — قياس مايكسرش حاجة
        pass


@router.post("/memory", status_code=201)
async def add_memory_item(
    body: MemoryCreateRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """إضافة بند للذاكرة — مكرر؟ بيترجّع الموجود بدل ما يتكرر."""
    from app.memory_repository import MemoryRepositoryError

    try:
        item = await MemoryRepository(session).create(
            owner_id=_owner_id(user),
            memory_type=body.memory_type,
            content=body.content,
            metadata={"source": (body.source or "user"),
                      "said_at": datetime.now(timezone.utc).isoformat()},
        )
    except MemoryRepositoryError as exc:
        raise _error("memory_refused", str(exc), 422)
    return {"item": {**_memory_item(item)}, "deduped": bool(item.get("deduped"))}


@router.patch("/memory/{memory_id}")
async def edit_memory_item(
    memory_id: UUID,
    body: MemoryUpdateRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """تعديل بند — المستخدم بيصحّح المعلومة مش بيمسحها بس."""
    from app.memory_repository import MemoryRepositoryError

    try:
        item = await MemoryRepository(session).update(
            owner_id=_owner_id(user), memory_id=memory_id, content=body.content
        )
    except MemoryRepositoryError as exc:
        raise _error("memory_refused", str(exc), 422)
    if item is None:
        raise _error("memory_not_found", "البند ده مش موجود.", 404)
    return {"item": _memory_item(item)}


@router.delete("/memory/{memory_id}")
async def forget_memory_item(
    memory_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """المستخدم بيمسح بند من اللي كيميت فاكره — مسح ناعم، مش محو من السجل."""
    deleted = await MemoryRepository(session).delete(
        owner_id=_owner_id(user), memory_id=memory_id
    )
    if not deleted:
        raise _error("memory_not_found", "البند ده مش موجود.", 404)
    return {"deleted": True, "id": str(memory_id)}


@router.post(
    "/conversations/{conversation_id}/draft",
    status_code=status.HTTP_201_CREATED,
)
async def draft_conversation_reply(
    conversation_id: UUID,
    body: DraftReplyRequest | None = None,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """
    Draft a reply to the newest inbound message in a conversation.

    Same path as an inbound draft: it lands in the outbox as a draft and
    waits for approval. This is also how a Telegram conversation gets a
    draft, since Telegram inbound is recorded but not shown as a thread.
    """
    owner_id = _owner_id(user)

    recipient = await _get_owner_recipient(
        session,
        owner_id=owner_id,
        recipient_id=conversation_id,
    )
    if recipient is None:
        raise _error(
            "conversation_not_found",
            "Conversation was not found.",
            404,
        )

    result = await BrainService(
        session,
        settings=settings,
    ).draft_for_conversation(
        owner_id=owner_id,
        connector_account_id=UUID(str(recipient["connector_account_id"])),
        recipient_id=conversation_id,
        provider=str(recipient["provider"]),
        instruction=body.instruction if body else None,
    )

    if result["status"] == "disabled":
        raise _error(
            "brain_disabled",
            "Drafting is off: add the model key in Settings (or set "
            "KEMET_LLM_API_KEY).",
            503,
        )

    if result["status"] == "failed":
        raise _error(
            "brain_failed",
            str(result.get("error") or "The model did not answer."),
            502,
        )

    if result["status"] == "skipped":
        return {
            "status": "skipped",
            "reason": result.get("reason"),
        }

    return {
        "status": "drafted",
        "id": result.get("outbox_id"),
        "text": result.get("reply"),
        "payload_digest": result.get("payload_digest"),
    }


class AskRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4096)


@router.post(
    "/conversations/{conversation_id}/ask",
    status_code=status.HTTP_202_ACCEPTED,
)
async def ask_in_conversation(
    conversation_id: UUID,
    body: AskRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """
    A message he types in the app, taken as his turn in the conversation.

    With one-conversation mode on it is answered once and the answer is
    drafted for every channel he can be reached on, so the app, WhatsApp and
    Telegram carry the same exchange.
    """
    owner_id = _owner_id(user)

    if not unified.enabled(settings):
        raise _error(
            "unified_disabled",
            "One conversation across channels is switched off.",
            409,
        )

    text_body = body.text.strip()

    if not text_body:
        raise _error("invalid_text", "Message text cannot be empty.", 400)

    channels = await unified.channels_for_person(
        session,
        owner_id=owner_id,
        person_id=conversation_id,
    )
    if not channels:
        raise _error(
            "conversation_not_found",
            "Conversation was not found.",
            404,
        )

    primary = channels[0]
    provider_message_id = f"app:{uuid4().hex}"

    # His side of the thread. The provider column records where it was typed;
    # the answer still leaves on the person's own channels.
    await session.execute(
        text(
            """
            INSERT INTO public.kemet_inbound_messages (
                owner_id,
                connector_account_id,
                recipient_id,
                provider,
                provider_message_id,
                message_kind,
                body,
                provider_event_at,
                created_at
            )
            VALUES (
                :owner_id,
                :account_id,
                :recipient_id,
                'app',
                :provider_message_id,
                'text',
                :body,
                now(),
                now()
            )
            """
        ),
        {
            "owner_id": owner_id,
            "account_id": primary["connector_account_id"],
            "recipient_id": primary["id"],
            "provider_message_id": provider_message_id,
            "body": text_body[:4096],
        },
    )
    await session.commit()

    result = await BrainService(
        session,
        settings=settings,
    ).draft_for_inbound(
        account={
            "id": str(primary["connector_account_id"]),
            "owner_id": str(owner_id),
        },
        recipient_id=primary["id"],
        inbound_text=text_body,
        provider_message_id=provider_message_id,
        provider=str(primary["provider"]),
    )

    if result.get("status") == "disabled":
        raise _error(
            "brain_disabled",
            "Drafting is off: add the model key in Settings (or set "
            "KEMET_LLM_API_KEY).",
            503,
        )

    return {
        "status": result.get("status"),
        "reason": result.get("reason"),
        "turn_id": result.get("turn_id"),
        "reply": result.get("reply"),
        "drafts": result.get("drafts", []),
        "skipped": result.get("skipped", []),
    }


@router.get("/curriculum/coverage")
async def curriculum_coverage(session: AsyncSession = Depends(get_session),
                              user=Depends(get_current_user)):
    """أرقام جدول المنهج: اللي في الفهرس واللي محمّل في الجدول فعلًا."""
    from app.brain import curriculum

    try:
        index_counts = curriculum.counts()
    except (OSError, ValueError) as error:
        index_counts = {"error": f"فهرس المنهج مش متاح: {type(error).__name__}"}
    try:
        loaded = await curriculum.coverage(session)
    except Exception:  # noqa: BLE001 — الجدول ممكن يكون لسه مش موجود
        await session.rollback()
        loaded = {"banks": 0, "subjects": 0, "branches": 0, "questions": 0}
    return {"index": index_counts, "loaded": loaded}


@router.get("/tools/subjects")
async def tools_by_subject(user=Depends(get_current_user)):
    """تصنيف الأدوات على المواد — تقريبي، والأداة الغامضة «غير مصنّف»."""
    from app.brain import tool_subjects

    return tool_subjects.registry()


def _doctor_guard(token: str | None) -> None:
    """راوتات التشخيص بتكشف حالة السيرفر — مش للطلبة.

    من غير `KEMET_DOCTOR_TOKEN` مضبوط في البيئة الراوت مش موجود أصلًا (404)،
    وبتوكن غلط 403. التوكين نفسه مايتطبعش ولا يترجع.
    """
    import hmac
    import os

    from fastapi import HTTPException

    configured = os.environ.get("KEMET_DOCTOR_TOKEN", "")
    if not configured:
        raise HTTPException(status_code=404, detail="Not Found")
    if not token or not hmac.compare_digest(str(token), configured):
        raise HTTPException(status_code=403, detail="Forbidden")


@router.get("/doctor/secrets")
async def doctor_secrets(x_kemet_doctor: str | None = Header(default=None, alias="X-Kemet-Doctor"),
                         user=Depends(get_current_user)):
    """بند ٧: مفيش مفتاح مزوّد مكتوب في الكود أو الإعدادات (تشخيص محلي بس)."""
    from app.brain import secret_scan

    _doctor_guard(x_kemet_doctor)
    return secret_scan.report()


@router.get("/doctor/processes")
async def doctor_processes(x_kemet_doctor: str | None = Header(default=None, alias="X-Kemet-Doctor"),
                           user=Depends(get_current_user)):
    """بند ٨: صفر استدعاء عملية خارجية بره مسارات الوسائط (تشخيص محلي بس)."""
    from app.brain import process_guard

    _doctor_guard(x_kemet_doctor)
    findings = process_guard.scan()
    return {"ok": not findings, "count": len(findings), "findings": findings[:20],
            "allowed": sorted(process_guard.ALLOWED)}


@router.get("/whatsapp/quota")
async def whatsapp_quota_state(user=Depends(get_current_user)):
    """عدّاد رسائل واتساب الصادرة الشهرية: العدد والسقف والباقي والتحذير."""
    from app.brain import whatsapp_quota

    return await whatsapp_quota.decision()


@router.post("/vision/read")
async def vision_read(payload: dict | None = None, user=Depends(get_current_user)):
    """قراءة صورة: النص المستخرج + الموديل + الزمن. مفيش تخزين ولا إرسال لغير المزوّد."""
    import base64
    import time as _time

    from app import vision

    body = payload or {}
    raw = str(body.get("image_b64") or "")
    prompt = str(body.get("prompt") or "").strip() or (
        "استخرج كل النص العربي في الصورة حرفيًا. اكتب النص فقط بدون شرح.")
    mime_type = str(body.get("mime_type") or "image/jpeg").strip().lower()
    try:
        data = base64.b64decode(raw.split(",")[-1])
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=422, detail="image_b64 مش صالح") from None
    images = vision.usable_images([(mime_type, data)])
    if not images:
        raise HTTPException(status_code=422,
                            detail="الصورة مش مدعومة أو أكبر من ٤ ميجا")
    entry = vision.available_entry()
    if entry is None:
        return {"ok": False, "reason": "مفيش مزوّد رؤية متاح",
                "model": "", "text": "", "ms": 0}
    started = _time.monotonic()
    collected = ""
    used_model = vision._model_for(entry)
    errors: list[str] = []
    # كل مسار رؤية بياخد دوره: لو الأول رفض (موديل مرفوع أو حصة خلصت) بنجرّب
    # اللي بعده بدل ما الدور يفشل على طول. (١٧ ديسمبر ٢٠٢٦)
    async for event in vision.stream_answer(prompt, images):
        if event[0] == "route":
            used_model = event[2]
        elif event[0] == "delta":
            collected += event[1]
        elif event[0] == "failed":
            errors = list(event[1])
    ms = int((_time.monotonic() - started) * 1000)
    if not collected:
        return {"ok": False, "reason": " | ".join(errors)[:600],
                "model": used_model, "text": "", "ms": ms,
                "tried": [route["entry"].key + "/" + route["model"]
                          for route in vision.vision_routes()]}
    return {"ok": True, "reason": "", "model": used_model,
            "text": collected, "ms": ms, "errors": errors[:4]}


@router.get("/curriculum/internal-search")
async def curriculum_internal_search(q: str = Query(..., min_length=1),
                                     k: int = Query(5, ge=1, le=20),
                                     session: AsyncSession = Depends(get_session),
                                     user=Depends(get_current_user)):
    """بحث داخلي في المقاطع التجريبية — للمالك بس، مش للطالب."""
    from app.brain import retrieval

    hits = await retrieval.search(session, q, k, include_internal=True)
    return {
        "query": q,
        "count": len(hits),
        "internal_only": True,
        "note": retrieval.answer_note(hits),
        "hits": [
            {"doc_id": hit["doc_id"], "page": hit["page"],
             "heading": hit["heading"], "rank": round(float(hit["rank"]), 4),
             "excerpt": hit["body"][:220],
             "citation": _document_citation(hit)}
            for hit in hits
        ],
    }
