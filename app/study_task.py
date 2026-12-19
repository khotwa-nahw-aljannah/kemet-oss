"""Work the student asks for and then leaves: «جهزلي مراجعة على كذا».

The point is that he does not have to sit in the chat. He asks, the request is
stored, and the worker builds it and sends one message when it is ready.

The limits are the design, not decoration:

* one job per student at a time (a partial unique index holds that);
* three jobs a day, counted from the table;
* at most 20 questions in the file, 10 steps and 90 seconds to build it;
* a plain message from him does not stop it; «إلغاء» does, and a new request
  replaces it.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

logger = logging.getLogger(__name__)

KIND_REVIEW = "review"
MAX_QUESTIONS = 20
MAX_STEPS = 10
MAX_SECONDS = 90
MAX_PER_DAY = 3
CANCEL_WORDS = ("إلغاء", "الغاء", "ألغ", "الغي")

# Fixed lines. Every one of them is words the student reads, so they are
# approved before they ship, and they are the only text this module writes.
ACK_LINE = "شغال على المراجعة، هبعتهالك أول ما تخلص."
CANCEL_LINE = "تمام، لغيت المراجعة."
CAPPED_LINE = "وصلت لحد هنا. المراجعة ناقصة، جرّب تطلبها تاني بعدين."
ALREADY_LINE = "فيه مراجعة شغالة عندك دلوقتي. لما تخلص هبعتهالك."

_REVIEW_WORDS = ("مراجعة", "مراجعه", "راجعلي", "امتحنّي", "امتحني")


def _norm(text_value: str) -> str:
    return " ".join((text_value or "").split())


def cancel_request(message: str) -> bool:
    """Is this message asking to drop the job?"""
    lowered = _norm(message)
    return any(word in lowered for word in CANCEL_WORDS)


def review_request(message: str) -> str | None:
    """The topic of a review the student asked for, or None.

    Only an explicit ask counts: a message that merely mentions a subject is
    a question, not a job.
    """
    from app import word_match
    from app.study_followup import TOPIC_LEAVES

    lowered = _norm(message)
    if not any(word in lowered for word in _REVIEW_WORDS):
        return None
    for topic in TOPIC_LEAVES:
        if word_match.word_in(topic, lowered):
            return topic
    return None


async def running_task(
    session: AsyncSession, student_key: str
) -> dict[str, Any] | None:
    row = (
        await session.execute(
            text(
                "SELECT id::text AS id, topic, status FROM public.kemet_study_tasks "
                "WHERE student_key = :key AND status IN ('queued', 'running') "
                "LIMIT 1"
            ),
            {"key": student_key},
        )
    ).mappings().first()
    return dict(row) if row else None


async def cancel(session: AsyncSession, student_key: str) -> bool:
    """Drop whatever is running for this student. True when something was."""
    result = await session.execute(
        text(
            "UPDATE public.kemet_study_tasks SET status = 'canceled', "
            "finished_at = now() "
            "WHERE student_key = :key AND status IN ('queued', 'running')"
        ),
        {"key": student_key},
    )
    await session.commit()
    return bool(result.rowcount)


async def start(
    session: AsyncSession, *, student_key: str, topic: str, now: datetime | None = None
) -> str | None:
    """Queue one review. Returns its id, or None when a limit said no."""
    moment = now or datetime.now(timezone.utc)
    day_start = moment.astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    today = (
        await session.execute(
            text(
                "SELECT count(*) AS n FROM public.kemet_study_tasks "
                "WHERE student_key = :key AND created_at >= :day_start"
            ),
            {"key": student_key, "day_start": day_start},
        )
    ).mappings().first()
    if int(today["n"] or 0) >= MAX_PER_DAY:
        return None
    # A new request replaces the old job instead of queueing behind it.
    await session.execute(
        text(
            "UPDATE public.kemet_study_tasks SET status = 'replaced', "
            "finished_at = now() "
            "WHERE student_key = :key AND status IN ('queued', 'running')"
        ),
        {"key": student_key},
    )
    row = (
        await session.execute(
            text(
                "INSERT INTO public.kemet_study_tasks "
                "(student_key, kind, topic, status) "
                "VALUES (:key, :kind, :topic, 'queued') RETURNING id::text AS id"
            ),
            {"key": student_key, "kind": KIND_REVIEW, "topic": topic},
        )
    ).mappings().first()
    await session.commit()
    return str(row["id"]) if row else None


def questions_for(topic: str, limit: int = MAX_QUESTIONS) -> list[str]:
    """Up to `limit` questions from the banks for one subject."""
    from app import banks
    from app import word_match
    from app.study_followup import TOPIC_LEAVES

    prefix = TOPIC_LEAVES.get(topic)
    if not prefix:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for passage in banks.index().passages:
        leaf = str(passage.get("leaf") or "")
        question = str(passage.get("question") or "").strip()
        if not leaf.startswith(prefix + "_") or not question:
            continue
        if question in seen:
            continue
        seen.add(question)
        out.append(question)
        if len(out) >= limit:
            break
    return out


def render_review(topic: str, questions: list[str]) -> str:
    """The message the student gets: the topic, then the questions."""
    lines = [f"مراجعة على {topic} — {len(questions)} سؤال:"]
    for number, question in enumerate(questions, start=1):
        lines.append(f"{number}. {question}")
    return "\n".join(lines)


async def build_one(
    session_factory: async_sessionmaker, *, task: dict[str, Any]
) -> dict[str, Any]:
    """Build and send one queued job, within the step and time caps."""
    started = time.monotonic()
    steps = 0
    questions: list[str] = []
    while steps < MAX_STEPS and len(questions) < MAX_QUESTIONS:
        steps += 1
        if time.monotonic() - started > MAX_SECONDS:
            return {"status": "capped", "task": task, "steps": steps}
        chunk = questions_for(task["topic"], limit=MAX_QUESTIONS - len(questions))
        questions = chunk
        break
    if not questions:
        return {"status": "empty", "task": task, "steps": steps}
    return {
        "status": "ready",
        "task": task,
        "steps": steps,
        "body": render_review(task["topic"], questions[:MAX_QUESTIONS]),
        "count": len(questions[:MAX_QUESTIONS]),
    }


async def run_due(
    session_factory: async_sessionmaker, *, limit: int = 3
) -> dict[str, int]:
    """Build every queued job, send it as one message, record what happened."""
    from app.brain.drafting import BrainService
    from app.config import settings
    from app import student_memory

    counts = {"sent": 0, "capped": 0, "empty": 0, "failed": 0}
    async with session_factory() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT t.id::text AS id, t.student_key, t.topic, "
                    "       a.channel, a.recipient, a.owner_id, a.connector_account_id "
                    "FROM public.kemet_study_tasks t "
                    "JOIN public.kemet_student_addresses a "
                    "  ON a.student_key = t.student_key "
                    "WHERE t.status = 'queued' "
                    "ORDER BY t.created_at "
                    "LIMIT :limit"
                ),
                {"limit": limit},
            )
        ).mappings().all()
    for row in rows:
        task = dict(row)
        if task["owner_id"] is None or task["connector_account_id"] is None:
            continue
        built = await build_one(session_factory, task=task)
        if built["status"] == "capped":
            body, status, count = CAPPED_LINE, "capped", 0
            counts["capped"] += 1
        elif built["status"] == "empty":
            body, status, count = CAPPED_LINE, "empty", 0
            counts["empty"] += 1
        else:
            body, status, count = built["body"], "done", built["count"]
        try:
            async with session_factory() as session:
                service = BrainService(session, settings=settings)
                draft = await service._create_draft(
                    owner_id=task["owner_id"],
                    connector_account_id=task["connector_account_id"],
                    recipient_id=task["recipient"],
                    provider=task["channel"],
                    text_body=body,
                    idempotency_key=f"task:{task['id']}",
                )
                if draft.get("status") == "failed":
                    counts["failed"] += 1
                    continue
                await service._auto_approve_own_chat(
                    draft, recipient_id=task["recipient"]
                )
                await session.execute(
                    text(
                        "UPDATE public.kemet_study_tasks SET status = :status, "
                        "question_count = :count, finished_at = now() "
                        "WHERE id = :id"
                    ),
                    {"status": status, "count": count, "id": task["id"]},
                )
                await session.commit()
            if status == "done":
                counts["sent"] += 1
        except Exception as exc:  # one job's failure never stops the rest
            logger.warning("study task failed: %s", type(exc).__name__)
            counts["failed"] += 1
    return counts
