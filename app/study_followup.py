"""One review question, sent by KEMET itself, on a topic the student asked.

The rules are deliberately tight, because a message nobody asked for is the
fastest way to lose a student:

* one message per topic, ever (a unique row makes a second one impossible);
* at most one a day per student;
* between 1 and 24 hours after the student's last message, never later: a
  topic that has gone stale is dropped, not sent late;
* an hour for a topic the student struggled with or a student who has been
  asking a lot, half the window for everyone else;
* never while the student is mid-conversation, and only between 9 and 21;
* off with one word, and the switch is remembered.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

logger = logging.getLogger(__name__)

CAIRO = ZoneInfo("Africa/Cairo")
MIN_HOURS_HARD = 1
MIN_HOURS_EASY = 12
MAX_HOURS = 24
ACTIVE_WINDOW_HOURS = 24
ACTIVE_MIN_MESSAGES = 3
ACTIVE_DAYS = 7
DAY_START_HOUR = 9
DAY_END_HOUR = 21
BATCH = 3

OPT_OUT_WORDS = ("بلاش متابعة", "وقف المتابعة", "متابعة أوف", "الغاء المتابعة")
OPT_IN_WORDS = ("فعّل المتابعة", "فعل المتابعة", "متابعة أون", "رجع المتابعة")
OPT_OUT_REPLY = "تمام، وقفت المتابعة."
OPT_IN_REPLY = "رجّعت المتابعة."


def control(text: str) -> str | None:
    """Is this message asking to stop or restart the follow-ups?"""
    lowered = " ".join((text or "").split())
    if any(word in lowered for word in OPT_OUT_WORDS):
        return "off"
    if any(word in lowered for word in OPT_IN_WORDS):
        return "on"
    return None


async def apply_control(
    session: AsyncSession, channel: str, peer_id: str, message: str
) -> str | None:
    """Turn the switch, and answer with the one line that says so."""
    from app import student_memory

    action = control(message)
    if action is None:
        return None
    key = student_memory.student_key(channel, peer_id)
    await session.execute(
        text(
            "INSERT INTO public.kemet_student_memory (student_key, channel, followups_off) "
            "VALUES (:key, :channel, :off) "
            "ON CONFLICT (student_key) DO UPDATE SET followups_off = :off"
        ),
        {"key": key, "channel": channel, "off": action == "off"},
    )
    await session.commit()
    return OPT_OUT_REPLY if action == "off" else OPT_IN_REPLY


def _message(topic: str, question: str) -> str:
    return (
        f"سألت قبل كده عن {topic}. جرّب السؤال ده من نفس الباب: {question}\n"
        "لو مش عايز رسائل زي دي اكتب: بلاش متابعة"
    )


def _in_sending_hours(moment: datetime) -> bool:
    local = moment.astimezone(CAIRO)
    return DAY_START_HOUR <= local.hour < DAY_END_HOUR


def _recent_count(recent: Any, anchor: datetime, *, hours: int) -> int:
    """How many messages this student sent in the `hours` before `anchor`."""
    since = anchor - timedelta(hours=hours)
    count = 0
    for item in recent or []:
        if not isinstance(item, dict):
            continue
        try:
            at = datetime.fromisoformat(str(item.get("at")))
        except (TypeError, ValueError):
            continue
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        if since <= at <= anchor:
            count += 1
    return count


def is_hard(topics: dict[str, Any], misses: dict[str, Any], topic: str) -> bool:
    """Did this student struggle with this topic?

    Two signals: a question KEMET could not answer at all (any recorded
    miss), or the same topic asked more than once.
    """
    if int(len(misses or {})):
        return True
    return int((topics or {}).get(topic) or 0) >= 2


def is_active(recent: Any, anchor: datetime) -> bool:
    """Was this student asking a lot just before the quiet stretch?"""
    return (
        _recent_count(recent, anchor, hours=ACTIVE_WINDOW_HOURS)
        >= ACTIVE_MIN_MESSAGES
    )


def hours_before_sending(
    topics: dict[str, Any],
    misses: dict[str, Any],
    recent: Any,
    topic: str,
    anchor: datetime,
) -> int:
    """How long after the last message this student may hear from KEMET."""
    if is_hard(topics, misses, topic) or is_active(recent, anchor):
        return MIN_HOURS_HARD
    return MIN_HOURS_EASY


async def due_students(
    session: AsyncSession, *, now: datetime | None = None, limit: int = BATCH
) -> list[dict[str, Any]]:
    """Who should get one message now, and about which topic."""
    moment = now or datetime.now(timezone.utc)
    if not _in_sending_hours(moment):
        return []
    idle_before = moment - timedelta(hours=MIN_HOURS_HARD)
    too_late = moment - timedelta(hours=MAX_HOURS)
    active_since = moment - timedelta(days=ACTIVE_DAYS)
    day_start = moment.astimezone(CAIRO).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    rows = (
        await session.execute(
            text(
                """
                SELECT m.student_key, m.topics, m.misses, m.recent, m.updated_at,
                       a.channel, a.recipient,
                       a.owner_id, a.connector_account_id
                FROM public.kemet_student_memory m
                JOIN public.kemet_student_addresses a
                  ON a.student_key = m.student_key
                WHERE m.followups_off = false
                  AND m.asked_count > 0
                  AND m.updated_at <= :idle_before
                  AND m.updated_at >= :too_late
                  AND m.updated_at >= :active_since
                  AND NOT EXISTS (
                      SELECT 1 FROM public.kemet_study_followups f
                      WHERE f.student_key = m.student_key
                        AND f.sent_at >= :day_start
                  )
                ORDER BY m.updated_at DESC
                LIMIT :limit
                """
            ),
            {
                "idle_before": idle_before,
                "too_late": too_late,
                "active_since": active_since,
                "day_start": day_start,
                "limit": limit,
            },
        )
    ).mappings().all()
    out: list[dict[str, Any]] = []
    for row in rows:
        topics = dict(row["topics"] or {})
        if not topics:
            continue
        already = {
            item["topic"]
            for item in (
                await session.execute(
                    text(
                        "SELECT topic FROM public.kemet_study_followups "
                        "WHERE student_key = :key"
                    ),
                    {"key": row["student_key"]},
                )
            ).mappings().all()
        }
        choices = [t for t in topics if t not in already]
        if not choices:
            continue
        topic = max(choices, key=lambda t: int(topics[t]))
        anchor = row["updated_at"]
        if anchor.tzinfo is None:
            anchor = anchor.replace(tzinfo=timezone.utc)
        # A topic that has waited longer than the window is dropped, not sent
        # late: the student has moved on by then.
        if (moment - anchor) > timedelta(hours=MAX_HOURS):
            continue
        need = hours_before_sending(
            topics, dict(row["misses"] or {}), row["recent"], topic, anchor
        )
        if (moment - anchor) < timedelta(hours=need):
            continue
        if row["owner_id"] is None or row["connector_account_id"] is None:
            continue
        out.append(
            {
                "student_key": row["student_key"],
                "channel": row["channel"],
                "recipient": row["recipient"],
                "owner_id": row["owner_id"],
                "connector_account_id": row["connector_account_id"],
                "topic": topic,
            }
        )
    return out


TOPIC_LEAVES = {
    "الفقه": "fiqh",
    "التفسير": "tafsir",
    "الفيزياء": "phy",
    "الكيمياء": "chem",
    "الأحياء": "bio",
    "الحديث": "mthr",
}


def review_question(topic: str, seed: str) -> str | None:
    """One question from the same subject, the same one every time for a seed."""
    from app import banks

    prefix = TOPIC_LEAVES.get(topic)
    if not prefix:
        return None
    index = banks.index()
    items = [
        passage
        for passage in index.passages
        if str(passage.get("leaf") or "").startswith(prefix + "_")
        and str(passage.get("question") or "").strip()
    ]
    if not items:
        return None
    pick = int(hashlib.sha256((seed + "|" + topic).encode("utf-8")).hexdigest()[:8], 16)
    return str(items[pick % len(items)]["question"]).strip()


async def send_due(
    session_factory: async_sessionmaker,
    *,
    now: datetime | None = None,
    batch: int = BATCH,
) -> dict[str, int]:
    """Send at most one review message per due student. Returns counts."""
    from app.brain.drafting import BrainService
    from app.config import settings

    moment = now or datetime.now(timezone.utc)
    counts = {"sent": 0, "skipped": 0, "failed": 0}
    async with session_factory() as session:
        students = await due_students(session, now=moment, limit=batch)
    for student in students:
        question = review_question(student["topic"], student["student_key"])
        if not question:
            counts["skipped"] += 1
            continue
        body = _message(student["topic"], question)
        try:
            async with session_factory() as session:
                service = BrainService(session, settings=settings)
                draft = await service._create_draft(
                    owner_id=student["owner_id"],
                    connector_account_id=student["connector_account_id"],
                    recipient_id=student["recipient"],
                    provider=student["channel"],
                    text_body=body,
                    idempotency_key=(
                        f"study:{student['student_key']}:{student['topic']}"
                    ),
                )
                if draft.get("status") == "failed":
                    counts["failed"] += 1
                    continue
                await service._auto_approve_own_chat(
                    draft, recipient_id=student["recipient"]
                )
                await session.execute(
                    text(
                        "INSERT INTO public.kemet_study_followups "
                        "(student_key, topic, sent_at) VALUES (:key, :topic, :now) "
                        "ON CONFLICT (student_key, topic) DO NOTHING"
                    ),
                    {
                        "key": student["student_key"],
                        "topic": student["topic"],
                        "now": moment,
                    },
                )
                await session.commit()
            counts["sent"] += 1
        except Exception as exc:  # one student's failure never stops the rest
            logger.warning("study follow-up failed: %s", type(exc).__name__)
            counts["failed"] += 1
    return counts
