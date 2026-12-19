"""The initiative worker's state: what KEMET already started on its own.

The gate in `app/brain/initiative.py` decides; this module remembers. One row
per owner holds the day it last suggested, how many times that day, when the
last one went out, and the recent texts (so the same suggestion is never
repeated).

Nothing here writes a message: the caller takes the decision and sends. That
keeps the rule that KEMET only speaks when the gate says it may, and keeps
this file testable without a model.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text

from app.brain import initiative

logger = logging.getLogger(__name__)

HANDLER_NAME = "initiative.suggest"
MAX_RECENT = 20


@dataclass(frozen=True)
class State:
    sent_on: date | None = None
    sent_count: int = 0
    last_sent_at: datetime | None = None
    recent_texts: tuple[str, ...] = ()


async def load_state(session: Any, owner_id: UUID) -> State:
    try:
        result = await session.execute(
            text(
                """
                SELECT sent_on, sent_count, last_sent_at, recent_texts
                FROM kemet_initiative_state
                WHERE owner_id = :owner_id
                """
            ),
            {"owner_id": owner_id},
        )
        row = result.mappings().first()
    except Exception:                      # missing table, dead connection
        logger.warning("initiative state unreadable", exc_info=True)
        return State()
    if not row:
        return State()
    raw = row["recent_texts"] or []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = []
    return State(
        sent_on=row["sent_on"],
        sent_count=int(row["sent_count"] or 0),
        last_sent_at=row["last_sent_at"],
        recent_texts=tuple(str(item) for item in raw)[-MAX_RECENT:],
    )


async def record_sent(
    session: Any,
    owner_id: UUID,
    *,
    when: datetime,
    day: date,
    text_sent: str,
    state: State,
) -> bool:
    """Count one suggestion. Returns False when the row could not be written."""
    same_day = state.sent_on == day
    count = state.sent_count + 1 if same_day else 1
    recent = list(state.recent_texts)
    if text_sent:
        recent.append(text_sent)
    recent = recent[-MAX_RECENT:]
    try:
        await session.execute(
            text(
                """
                INSERT INTO kemet_initiative_state
                    (owner_id, sent_on, sent_count, last_sent_at, recent_texts, updated_at)
                VALUES
                    (:owner_id, :sent_on, :sent_count, :last_sent_at,
                     CAST(:recent AS jsonb), now())
                ON CONFLICT (owner_id) DO UPDATE SET
                    sent_on = EXCLUDED.sent_on,
                    sent_count = EXCLUDED.sent_count,
                    last_sent_at = EXCLUDED.last_sent_at,
                    recent_texts = EXCLUDED.recent_texts,
                    updated_at = now()
                """
            ),
            {
                "owner_id": owner_id,
                "sent_on": day,
                "sent_count": count,
                "last_sent_at": when,
                "recent": json.dumps(recent, ensure_ascii=False),
            },
        )
        await session.commit()
        return True
    except Exception:
        logger.warning("initiative state not recorded", exc_info=True)
        return False


async def release_reservation(
    session: Any,
    owner_id: Any,
    *,
    day: Any,
    text_sent: str,
) -> bool:
    """الإرسال ما حصلش: نرجّع الحجز.

    `decide` بيحجز السقف قبل الإرسال عشان تشغيلين مايتفقوش على نفس اليوم.
    لكن لو الإرسال (أو المسودة) فشل، الحجز لازم يرجع: المستخدم ماخدش حاجة،
    والسقف مايتحرقش، والاقتراح مايتعلمش إنه اتقال.
    """
    state = await load_state(session, owner_id)
    if state.sent_on != day:
        return False
    new_count = max(0, int(state.sent_count) - 1)
    recent = [item for item in state.recent_texts if item != text_sent]
    await session.execute(
        text(
            """
            UPDATE public.kemet_initiative_state
            SET sent_count = :count,
                recent_texts = CAST(:recent AS jsonb),
                last_sent_at = CASE WHEN :count = 0 THEN NULL ELSE last_sent_at END,
                updated_at = now()
            WHERE owner_id = :owner_id
            """
        ),
        {
            "count": new_count,
            "recent": json.dumps(recent, ensure_ascii=False),
            "owner_id": owner_id,
        },
    )
    return True


async def decide(
    session: Any,
    owner_id: UUID,
    *,
    now: datetime,
    timezone: str = "Africa/Cairo",
    text_planned: str = "",
    enabled: bool = True,
    study_windows: tuple[tuple[int, int], ...] = (),
) -> dict[str, Any]:
    """Ask the gate, and record the send when it says yes.

    Recording happens here on purpose: the cap has to move in the same step
    that authorises the message, or two runs can both think the day is empty.
    """
    state = await load_state(session, owner_id)
    today = initiative.local_time(now, timezone).date()
    sent_today = state.sent_count if state.sent_on == today else 0
    verdict = initiative.may_suggest(
        now=now,
        timezone=timezone,
        enabled=enabled,
        sent_today=sent_today,
        last_sent_at=state.last_sent_at,
        text=text_planned,
        recent=state.recent_texts,
        study_windows=study_windows,
    )
    if verdict.blocked:
        return {"allowed": False, "reason": verdict.reason}
    recorded = await record_sent(
        session,
        owner_id,
        when=now,
        day=today,
        text_sent=text_planned,
        state=state,
    )
    if not recorded:
        return {"allowed": False, "reason": "not_recorded"}
    return {"allowed": True, "reason": verdict.reason}


async def fire_due_suggestions(
    session_factory: Any,
    *,
    propose: Any = None,
    client: Any = None,
    deliver: bool = False,
    now: datetime | None = None,
    timezone: str = "Africa/Cairo",
    study_windows: tuple[tuple[int, int], ...] = (),
    limit: int = 200,
) -> dict[str, int]:
    """One pass: for every owner, ask the gate, and record what it allows.

    `propose(owner_id)` returns the sentence KEMET would like to say, or None
    when it has nothing worth saying. Without it the pass only decides, which
    is what the tests use and what a dry run needs.
    """
    moment = now or datetime.now(initiative.ZoneInfo(timezone))
    counts = {"considered": 0, "allowed": 0, "blocked": 0, "proposed": 0, "drafted": 0}
    if propose is None and client is not None:
        async def propose(owner_id):            # noqa: ANN001 - local closure
            return await propose_for(client)
    try:
        async with session_factory() as session:
            result = await session.execute(
                text("SELECT id FROM public.kemet_users LIMIT :limit"),
                {"limit": int(limit)},
            )
            owners = [row[0] for row in result.all()]
    except Exception:
        logger.warning("initiative pass could not list owners", exc_info=True)
        return counts

    for owner_id in owners:
        counts["considered"] += 1
        if propose is None:
            # A dry run: ask the gate only, record nothing.
            try:
                async with session_factory() as session:
                    state = await load_state(session, owner_id)
                    today = initiative.local_time(moment, timezone).date()
                    dry = initiative.may_suggest(
                        now=moment,
                        timezone=timezone,
                        sent_today=state.sent_count if state.sent_on == today else 0,
                        last_sent_at=state.last_sent_at,
                        recent=state.recent_texts,
                        study_windows=study_windows,
                    )
                counts["allowed" if dry.allowed else "blocked"] += 1
            except Exception:
                logger.warning("initiative dry pass failed for %s", owner_id, exc_info=True)
                counts["blocked"] += 1
            continue
        planned = ""
        if propose is not None:
            try:
                planned = str(await propose(owner_id) or "")
            except Exception:
                logger.warning("proposal failed for %s", owner_id, exc_info=True)
                planned = ""
            if not planned:
                counts["blocked"] += 1
                continue
            counts["proposed"] += 1
        try:
            async with session_factory() as session:
                verdict = await decide(
                    session,
                    owner_id,
                    now=moment,
                    timezone=timezone,
                    text_planned=planned,
                    study_windows=study_windows,
                )
        except Exception:
            logger.warning("initiative decision failed for %s", owner_id, exc_info=True)
            counts["blocked"] += 1
            continue
        if verdict.get("allowed"):
            counts["allowed"] += 1
            if deliver and planned:
                try:
                    async with session_factory() as session:
                        draft = await draft_suggestion(
                            session,
                            owner_id,
                            text_suggested=planned,
                            day=initiative.local_time(moment, timezone).date(),
                        )
                        await session.commit()
                    if draft:
                        counts["drafted"] += 1
                    else:
                        # مفيش مسودة = مفيش إرسال: نرجّع الحجز.
                        async with session_factory() as session:
                            await release_reservation(
                                session,
                                owner_id,
                                day=initiative.local_time(moment, timezone).date(),
                                text_sent=planned,
                            )
                            await session.commit()
                except Exception:
                    logger.warning("suggestion draft failed for %s", owner_id, exc_info=True)
                    try:
                        async with session_factory() as session:
                            await release_reservation(
                                session,
                                owner_id,
                                day=initiative.local_time(moment, timezone).date(),
                                text_sent=planned,
                            )
                            await session.commit()
                    except Exception:
                        logger.warning("initiative release failed for %s", owner_id)
        else:
            counts["blocked"] += 1
    return counts


# --- the sentence itself, and the draft it becomes -------------------------

SUGGESTION_SYSTEM = (
    "أنت كيميت، مساعد أحمد الدراسي. اكتب اقتراحًا واحدًا قصيرًا (سطرين كتير) "
    "يفيده في مذاكرته الآن: خطوة واحدة عملية، بلا مقدمات وبلا خاتمة، بلا إيموجي، "
    "بلا قوائم، وبالعامية المصرية الخفيفة. لو مفيش حاجة مفيدة تقولها، اكتب: لا شيء."
)
NO_SUGGESTION = "لا شيء"
MAX_SUGGESTION_CHARS = 280


def clean_suggestion(text: str | None) -> str | None:
    """The model's line, or None when it had nothing worth saying."""
    body = " ".join(str(text or "").split()).strip()
    if not body:
        return None
    if body.strip(" .۔") in {NO_SUGGESTION, "لا شئ", "لاشيء"}:
        return None
    return body[:MAX_SUGGESTION_CHARS]


def build_client(settings: Any) -> Any:
    """The same client the reply path uses, built from the same settings."""
    from app.brain.client import OpenAIChatClient

    def setting(name: str, default: Any) -> Any:
        if isinstance(settings, dict):
            return settings.get(name, default)
        return getattr(settings, name, default)

    return OpenAIChatClient(
        base_url=str(setting("llm_base_url", "")),
        api_key=str(setting("llm_api_key", "")),
        model=str(setting("llm_model", "")),
        timeout_seconds=float(setting("llm_timeout_seconds", 25.0)),
        max_tokens=120,
        temperature=float(setting("llm_temperature", 0.4)),
    )


async def propose_for(client: Any, *, context: str = "") -> str | None:
    """Ask the model for one suggestion. No key, no client, no suggestion."""
    if client is None:
        return None
    from app.brain.client import ChatMessage

    prompt = SUGGESTION_SYSTEM
    if context:
        prompt = f"{prompt}\n\nسياق من آخر أيامه:\n{context}"
    try:
        reply = await client.complete([ChatMessage(role="user", content=prompt)])
    except Exception:
        logger.warning("suggestion call failed", exc_info=True)
        return None
    return clean_suggestion(reply)


async def draft_suggestion(
    session: Any,
    owner_id: UUID,
    *,
    text_suggested: str,
    day: date,
) -> dict[str, Any] | None:
    """Put the suggestion in the outbox as a draft the owner approves.

    Nothing is sent here: the draft waits for approval exactly like every
    other message KEMET writes.
    """
    from app.outbox_repository import OutboxRepository

    recipient = (
        await session.execute(
            text(
                "SELECT id, connector_account_id, provider "
                "FROM public.kemet_trusted_recipients "
                "WHERE owner_id = :o AND revoked_at IS NULL "
                "ORDER BY created_at DESC LIMIT 1"
            ),
            {"o": owner_id},
        )
    ).mappings().first()
    if recipient is None:
        return None
    return await OutboxRepository(session).create_draft(
        owner_id=owner_id,
        connector_account_id=recipient["connector_account_id"],
        recipient_id=recipient["id"],
        provider=recipient["provider"],
        message_kind="text",
        payload={"text": text_suggested},
        idempotency_key=f"initiative:{owner_id}:{day.isoformat()}",
    )
