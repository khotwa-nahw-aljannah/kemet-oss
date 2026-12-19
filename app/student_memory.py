"""What one student asked before, kept so the next answer can build on it.

The row is keyed by a hash of the channel and the peer id, never by the
phone number itself, so the table identifies nobody if it is ever dumped.
Every read and every write is scoped by that key: one student's row cannot
be returned for another student.

Nothing here chooses a bank item. The answer path reads this module only to
add one line when a question continues an earlier topic, and to tell the
composer how much detail this student usually wants.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

CHANNELS = ("whatsapp", "telegram", "app")
RECENT_LIMIT = 20
SALT_ENV = "KEMET_STUDENT_KEY_SALT"

SHORT_MARKERS = ("مختصر", "باختصار", "بسرعة", "قصير")
LONG_MARKERS = ("وضح أكتر", "وضح اكتر", "بالتفصيل", "فصل", "اشرح أكتر")


def student_key(channel: str, peer_id: str) -> str:
    """A stable key for one student on one channel, without the peer id.

    The formula lives in `app.person_identity` now, because the same digest
    keys a verified channel link: one hash, so a link row and a memory row for
    the same handle can never disagree.
    """
    from app import person_identity

    return person_identity.handle_digest(channel, peer_id)


def key_for(person_id: Any = None, *, channel: str = "", peer_id: str = "") -> str:
    """The memory key for a person, or for a channel when nobody is linked.

    One person on WhatsApp, Telegram and the app has one key, so a question
    asked on one surface reads what was said on another. An unlinked handle
    keeps its own key: a stranger who writes to the bot never reads the
    memory of the person next to him.
    """
    if person_id:
        from app import person_identity

        return person_identity.memory_key(person_id)
    return student_key(channel, peer_id)


def detail_request(question: str) -> str | None:
    """Did the student ask for less or more detail in this message?"""
    lowered = (question or "").strip().lower()
    if any(marker in lowered for marker in SHORT_MARKERS):
        return "short"
    if any(marker in lowered for marker in LONG_MARKERS):
        return "long"
    return None


def empty() -> dict[str, Any]:
    return {
        "topics": {},
        "recent": [],
        "misses": {},
        "detail_pref": "normal",
        "asked_count": 0,
    }


async def remember_address(
    session: AsyncSession,
    channel: str,
    peer_id: str,
    *,
    owner_id: Any = None,
    connector_account_id: Any = None,
) -> None:
    """Keep where this student can be reached, in its own table."""
    await session.execute(
        text(
            "INSERT INTO public.kemet_student_addresses "
            "(student_key, channel, recipient, owner_id, connector_account_id) "
            "VALUES (:key, :channel, :recipient, :owner, :account) "
            "ON CONFLICT (student_key) DO UPDATE SET "
            "channel = EXCLUDED.channel, recipient = EXCLUDED.recipient, "
            "owner_id = COALESCE(EXCLUDED.owner_id, kemet_student_addresses.owner_id), "
            "connector_account_id = COALESCE("
            "EXCLUDED.connector_account_id, kemet_student_addresses.connector_account_id)"
        ),
        {
            "key": student_key(channel, peer_id),
            "channel": channel,
            "recipient": peer_id,
            "owner": owner_id,
            "account": connector_account_id,
        },
    )


async def load(
    session: AsyncSession,
    channel: str,
    peer_id: str,
    *,
    person_id: Any = None,
) -> dict[str, Any]:
    """One student's memory, or an empty one. Never another student's."""
    key = key_for(person_id, channel=channel, peer_id=peer_id)
    row = (
        await session.execute(
            text(
                "SELECT topics, recent, misses, detail_pref, asked_count "
                "FROM public.kemet_student_memory WHERE student_key = :key"
            ),
            {"key": key},
        )
    ).mappings().first()
    if row is None:
        return empty()
    return {
        "topics": dict(row["topics"] or {}),
        "recent": list(row["recent"] or []),
        "misses": dict(row["misses"] or {}),
        "detail_pref": row["detail_pref"] or "normal",
        "asked_count": int(row["asked_count"] or 0),
    }


async def record(
    session: AsyncSession,
    channel: str,
    peer_id: str,
    *,
    question: str,
    topic: str,
    owner_id: Any = None,
    connector_account_id: Any = None,
    person_id: Any = None,
) -> dict[str, Any]:
    """Remember one answered question. Returns the memory after the write."""
    key = key_for(person_id, channel=channel, peer_id=peer_id)
    row = (
        await session.execute(
            text(
                "SELECT topics, recent, misses, detail_pref, asked_count "
                "FROM public.kemet_student_memory "
                "WHERE student_key = :key FOR UPDATE"
            ),
            {"key": key},
        )
    ).mappings().first()
    memory = empty() if row is None else {
        "topics": dict(row["topics"] or {}),
        "recent": list(row["recent"] or []),
        "misses": dict(row["misses"] or {}),
        "detail_pref": row["detail_pref"] or "normal",
        "asked_count": int(row["asked_count"] or 0),
    }
    topic = (topic or "").strip() or "عام"
    memory["topics"][topic] = int(memory["topics"].get(topic, 0)) + 1
    memory["recent"].append(
        {
            "q": (question or "").strip()[:200],
            "t": topic,
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
    )
    memory["recent"] = memory["recent"][-RECENT_LIMIT:]
    wanted = detail_request(question)
    if wanted:
        memory["detail_pref"] = wanted
    memory["asked_count"] += 1
    await session.execute(
        text(
            "INSERT INTO public.kemet_student_memory "
            "(student_key, channel, topics, recent, misses, detail_pref, "
            "asked_count, updated_at) "
            "VALUES (:key, :channel, CAST(:topics AS jsonb), CAST(:recent AS jsonb), "
            "CAST(:misses AS jsonb), :pref, :asked, now()) "
            "ON CONFLICT (student_key) DO UPDATE SET "
            "topics = EXCLUDED.topics, recent = EXCLUDED.recent, "
            "misses = EXCLUDED.misses, "
            "detail_pref = EXCLUDED.detail_pref, asked_count = EXCLUDED.asked_count, "
            "updated_at = now()"
        ),
        {
            "key": key,
            "channel": channel,
            "topics": json.dumps(memory["topics"], ensure_ascii=False),
            "recent": json.dumps(memory["recent"], ensure_ascii=False),
            "misses": json.dumps(memory["misses"], ensure_ascii=False),
            "pref": memory["detail_pref"],
            "asked": memory["asked_count"],
        },
    )
    await remember_address(
        session,
        channel,
        peer_id,
        owner_id=owner_id,
        connector_account_id=connector_account_id,
    )
    await session.commit()
    return memory


LEAF_TOPICS = {
    "fiqh": "الفقه",
    "tafsir": "التفسير",
    "phy": "الفيزياء",
    "chem": "الكيمياء",
    "bio": "الأحياء",
    "mthr": "الحديث",
}


def topic_for(bank_name: str | None, leaf: str | None = None) -> str:
    """The subject a bank item belongs to, as a student would name it."""
    # The leaf is the subject the bank was built for («fiqh_…»), and it is
    # the only reliable one: the name in front of the dash is the book
    # («المختار من الإقناع — حد السرقة»), which a student would not call a
    # topic.
    prefix = (leaf or "").split("_")[0].strip().lower()
    if prefix in LEAF_TOPICS:
        return LEAF_TOPICS[prefix]
    name = (bank_name or "").strip()
    if "—" in name:
        tail = name.split("—")[-1].strip()
        if tail:
            return tail
    return name or "عام"


SHORT_QUESTION_WORDS = 3


def search_text(question: str, memory: dict[str, Any] | None) -> str:
    """What to look up: the question, or the question with the one before it.

    «وإيه الدليل؟» carries no word a bank can be searched for. When this
    student asked something just before, that question goes in front of it
    for the search only; the yes/no check still reads the words the student
    actually typed, so the expansion can never turn an unrelated item into an
    answer.
    """
    text = (question or "").strip()
    if not memory:
        return text
    words = [w for w in re.split(r"\s+", text) if len(w.strip("؟?،,.!؛:")) > 1]
    if len(words) > SHORT_QUESTION_WORDS:
        return text
    recent = memory.get("recent") or []
    if not recent:
        return text
    last = str(recent[-1].get("q") or "").strip()
    if not last or last == text:
        return text
    return f"{last} {text}"


MISS_LIMIT = 40

# Approved wording (parent, 11 Dec 2026): the student asked this before and
# the books had no answer then either.
ASKED_BEFORE_LINE = (
    "السؤال ده سألته قبل كده وما لقيتلهوش إجابة في الكتب. "
    "جرّب صياغة تانية قريبة من كلمات الكتاب."
)


def _miss_key(question: str) -> str:
    return " ".join((question or "").split())[:120]


async def record_miss(
    session: AsyncSession,
    channel: str,
    peer_id: str,
    *,
    question: str,
    owner_id: Any = None,
    connector_account_id: Any = None,
    person_id: Any = None,
) -> dict[str, Any]:
    """Remember that this student asked something the banks could not answer."""
    key = key_for(person_id, channel=channel, peer_id=peer_id)
    row = (
        await session.execute(
            text(
                "SELECT misses FROM public.kemet_student_memory "
                "WHERE student_key = :key FOR UPDATE"
            ),
            {"key": key},
        )
    ).mappings().first()
    misses = dict((row or {}).get("misses") or {})
    asked = _miss_key(question)
    if asked:
        misses[asked] = int(misses.get(asked, 0)) + 1
        if len(misses) > MISS_LIMIT:
            for stale in list(misses)[: len(misses) - MISS_LIMIT]:
                misses.pop(stale, None)
    await session.execute(
        text(
            "INSERT INTO public.kemet_student_memory "
            "(student_key, channel, misses, updated_at) "
            "VALUES (:key, :channel, CAST(:misses AS jsonb), now()) "
            "ON CONFLICT (student_key) DO UPDATE SET "
            "misses = EXCLUDED.misses, updated_at = now()"
        ),
        {
            "key": key,
            "channel": channel,
            "misses": json.dumps(misses, ensure_ascii=False),
        },
    )
    await remember_address(
        session,
        channel,
        peer_id,
        owner_id=owner_id,
        connector_account_id=connector_account_id,
    )
    await session.commit()
    return misses


def asked_before_without_an_answer(memory: dict[str, Any] | None, question: str) -> int:
    """How many times this exact question was asked and not answered."""
    if not memory:
        return 0
    return int((memory.get("misses") or {}).get(_miss_key(question), 0))


def seen_before(memory: dict[str, Any], topic: str) -> int:
    """How many times this student asked about this topic before now."""
    return int((memory.get("topics") or {}).get((topic or "").strip(), 0))


def context_line(memory: dict[str, Any], topic: str) -> str | None:
    """One line tying this answer to the earlier one, or nothing."""
    if not topic:
        return None
    if seen_before(memory, topic) < 1:
        return None
    return f"زي ما قلنا قبل كده في {topic}:"


def effective_detail(memory: dict[str, Any] | None, question: str) -> str:
    """How much detail to give now: what this message asks for, else what he prefers."""
    wanted = detail_request(question)
    if wanted:
        return wanted
    return (memory or {}).get("detail_pref") or "normal"


def detail_hint(memory: dict[str, Any]) -> str:
    """How much detail this student usually wants, as a short instruction."""
    pref = (memory or {}).get("detail_pref") or "normal"
    if pref == "short":
        return "الطالب ده بيحب الرد المختصر: ابدأ بالإجابة في سطر واحد."
    if pref == "long":
        return "الطالب ده بيحب التفصيل: اذكر الدليل والتفصيل بعد الإجابة."
    return ""
