"""تتبّع النتائج: كل طلب بيفضل سجل مفتوح لحد ما يخلص."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone as _tz

STATES = ("open", "waiting", "done", "cancelled")
OWNERS = ("user", "assistant", "external")
DEFAULT_CHECK_MINUTES = 180

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS public.kemet_outcomes (
        id bigserial PRIMARY KEY,
        user_id text NOT NULL,
        title text NOT NULL,
        detail text NOT NULL DEFAULT '',
        state text NOT NULL DEFAULT 'open',
        owner text NOT NULL DEFAULT 'assistant',
        next_check_at timestamptz,
        nudges integer NOT NULL DEFAULT 0,
        source_message text NOT NULL DEFAULT '',
        closed_note text NOT NULL DEFAULT '',
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now(),
        closed_at timestamptz
    )""",
    # أعمدة اتضافت بعد أول إنشاء: CREATE IF NOT EXISTS مابيضيفش أعمدة.
    "ALTER TABLE public.kemet_outcomes "
    "ADD COLUMN IF NOT EXISTS source_message text NOT NULL DEFAULT ''",
    "ALTER TABLE public.kemet_outcomes "
    "ADD COLUMN IF NOT EXISTS closed_note text NOT NULL DEFAULT ''",
    "CREATE INDEX IF NOT EXISTS kemet_outcomes_open_idx "
    "ON public.kemet_outcomes (user_id, state, next_check_at)",
)


async def ensure_tables(session) -> None:
    from sqlalchemy import text

    for statement in SCHEMA:
        await session.execute(text(statement))
    await session.commit()


MAX_NUDGES = 2


async def open_outcome(session, *, user_id: str, title: str, detail: str = "",
                       owner: str = "assistant", state: str = "open",
                       check_minutes: int = DEFAULT_CHECK_MINUTES,
                       source_message: str = "") -> dict:
    from sqlalchemy import text

    if owner not in OWNERS:
        raise ValueError(f"مالك مش معروف: {owner}")
    if state not in STATES:
        raise ValueError(f"حالة مش معروفة: {state}")
    when = (datetime.now(_tz.utc) + timedelta(minutes=check_minutes)
            if check_minutes else None)
    row = await session.execute(
        text("INSERT INTO public.kemet_outcomes "
             "(user_id, title, detail, state, owner, next_check_at, source_message) "
             "VALUES (:user_id, :title, :detail, :state, :owner, :next, :source) RETURNING id"),
        {"user_id": str(user_id), "title": str(title).strip(), "detail": detail,
         "state": state, "owner": owner, "next": when,
         "source": str(source_message or "")[:500]},
    )
    outcome_id = int(row.scalar())
    await session.commit()
    return {"id": outcome_id, "title": title, "state": state, "owner": owner,
            "next_check_at": when.isoformat() if when else None}


async def open_list(session, user_id: str) -> list[dict]:
    from sqlalchemy import text

    rows = await session.execute(
        text("SELECT id, title, state, owner, next_check_at, nudges FROM public.kemet_outcomes "
             "WHERE user_id = :user_id AND state IN ('open', 'waiting') ORDER BY id"),
        {"user_id": str(user_id)},
    )
    return [{"id": int(r[0]), "title": r[1], "state": r[2], "owner": r[3],
             "next_check_at": r[4].isoformat() if r[4] else None,
             "nudges": int(r[5])} for r in rows.fetchall()]


async def set_state(session, user_id: str, outcome_id: int, state: str, *,
                    owner: str | None = None,
                    check_minutes: int | None = None) -> bool:
    from sqlalchemy import text

    if state not in STATES:
        raise ValueError(f"حالة مش معروفة: {state}")
    when = (None if state in ("done", "cancelled")
            else datetime.now(_tz.utc) + timedelta(minutes=check_minutes or DEFAULT_CHECK_MINUTES))
    result = await session.execute(
        text("UPDATE public.kemet_outcomes SET state = :state, "
             "owner = COALESCE(:owner, owner), next_check_at = CAST(:next AS timestamptz), "
             "updated_at = now(), "
             "closed_at = CASE WHEN :state IN ('done','cancelled') THEN now() ELSE NULL END "
             "WHERE id = :id AND user_id = :user_id"),
        {"state": state, "owner": owner, "next": when,
         "id": int(outcome_id), "user_id": str(user_id)},
    )
    await session.commit()
    return bool(result.rowcount)


async def due_for_check(session, now: datetime | None = None) -> list[dict]:
    from sqlalchemy import text

    moment = now or datetime.now(_tz.utc)
    rows = await session.execute(
        text("SELECT id, user_id, title, state, owner, nudges FROM public.kemet_outcomes "
             "WHERE state IN ('open','waiting') AND next_check_at IS NOT NULL "
             "AND next_check_at <= :now ORDER BY next_check_at LIMIT 50"),
        {"now": moment},
    )
    return [{"id": int(r[0]), "user_id": r[1], "title": r[2], "state": r[3],
             "owner": r[4], "nudges": int(r[5])} for r in rows.fetchall()]


def nudge_text(item: dict) -> str:
    who = {"user": "الدور عليك", "assistant": "أنا لسه شغال عليه",
           "external": "مستني رد من برّه"}.get(item["owner"], "متابعة")
    return f"متابعة: {item['title']} — {who}."


async def mark_nudged(session, outcome_id: int, check_minutes: int = DEFAULT_CHECK_MINUTES) -> dict:
    """تذكير واحد. بعد MAX_NUDGES الحلقة بتتقفل: «سيبتهالك» مش إزعاج."""
    from sqlalchemy import text

    row = (await session.execute(
        text("SELECT nudges FROM public.kemet_outcomes WHERE id = :id"),
        {"id": int(outcome_id)},
    )).fetchone()
    following = (int(row[0]) if row else 0) + 1
    if following >= MAX_NUDGES:
        await session.execute(
            text("UPDATE public.kemet_outcomes SET nudges = :nudges, state = 'waiting', "
                 "next_check_at = NULL, closed_note = 'سيبتهالك بعد تذكيرين', "
                 "updated_at = now() WHERE id = :id"),
            {"nudges": following, "id": int(outcome_id)},
        )
        await session.commit()
        return {"nudges": following, "closed": True, "note": "سيبتهالك — مش هفضل أزن"}
    await session.execute(
        text("UPDATE public.kemet_outcomes SET nudges = :nudges, "
             "next_check_at = :next, updated_at = now() WHERE id = :id"),
        {"nudges": following,
         "next": datetime.now(_tz.utc) + timedelta(minutes=max(check_minutes, 60)),
         "id": int(outcome_id)},
    )
    await session.commit()
    return {"nudges": following, "closed": False, "note": ""}
