"""جدولة المساعد: every_seconds | cron_expr | at، مع enable/disable وسجل تنفيذ.

مفيش croniter في البيئة، فمحلل الكرون مكتوب هنا: ٥ خانات، وكل خانة بتقبل
* أو رقم أو قائمة (a,b) أو مدى (a-b) أو خطوة (*/n).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone as _tz

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore

KINDS = ("every_seconds", "cron_expr", "at")
MIN_EVERY_SECONDS = 60
MAX_EVERY_SECONDS = 7 * 24 * 3600

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS public.kemet_schedules (
        id bigserial PRIMARY KEY,
        user_id text NOT NULL,
        channel text NOT NULL DEFAULT '',
        chat_id text NOT NULL DEFAULT '',
        action text NOT NULL,
        payload text NOT NULL DEFAULT '',
        kind text NOT NULL,
        expression text NOT NULL,
        timezone text NOT NULL DEFAULT 'Africa/Cairo',
        next_run_at timestamptz,
        enabled boolean NOT NULL DEFAULT true,
        created_at timestamptz NOT NULL DEFAULT now(),
        last_run_at timestamptz,
        run_count integer NOT NULL DEFAULT 0
    )""",
    """CREATE TABLE IF NOT EXISTS public.kemet_schedule_history (
        id bigserial PRIMARY KEY,
        schedule_id bigint NOT NULL,
        ran_at timestamptz NOT NULL DEFAULT now(),
        status text NOT NULL DEFAULT 'ok',
        note text NOT NULL DEFAULT ''
    )""",
)


def _zone(name: str):
    if ZoneInfo is None:
        return _tz.utc
    try:
        return ZoneInfo(name or "Africa/Cairo")
    except Exception:  # noqa: BLE001
        return ZoneInfo("Africa/Cairo")


def _field_matches(spec: str, value: int, low: int) -> bool:
    for piece in str(spec).split(","):
        piece = piece.strip()
        if not piece:
            continue
        if piece == "*":
            return True
        if piece.startswith("*/"):
            step = int(piece[2:] or 1)
            return (value - low) % max(1, step) == 0
        if "-" in piece:
            start, _, end = piece.partition("-")
            if int(start) <= value <= int(end):
                return True
            continue
        if int(piece) == value:
            return True
    return False


def cron_matches(expression: str, moment: datetime) -> bool:
    parts = str(expression or "").split()
    if len(parts) != 5:
        raise ValueError("الكرون لازم ٥ خانات: دقيقة ساعة يوم شهر يوم-الأسبوع")
    minute, hour, day, month, weekday = parts
    return (_field_matches(minute, moment.minute, 0)
            and _field_matches(hour, moment.hour, 0)
            and _field_matches(day, moment.day, 1)
            and _field_matches(month, moment.month, 1)
            and _field_matches(weekday, (moment.weekday() + 1) % 7, 0))


def next_run(kind: str, expression: str, tz_name: str,
             after: datetime | None = None) -> datetime:
    zone = _zone(tz_name)
    now = after or datetime.now(_tz.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=_tz.utc)
    if kind == "every_seconds":
        seconds = int(expression)
        if not (MIN_EVERY_SECONDS <= seconds <= MAX_EVERY_SECONDS):
            raise ValueError("كل كام ثانية لازم بين ٦٠ و٦٠٤٨٠٠")
        return now + timedelta(seconds=seconds)
    if kind == "at":
        when = datetime.fromisoformat(str(expression))
        if when.tzinfo is None:
            when = when.replace(tzinfo=zone)
        return when.astimezone(_tz.utc)
    if kind == "cron_expr":
        local = now.astimezone(zone).replace(second=0, microsecond=0) + timedelta(minutes=1)
        for _ in range(60 * 24 * 366):
            if cron_matches(expression, local):
                return local.astimezone(_tz.utc)
            local += timedelta(minutes=1)
        raise ValueError("الكرون ده مش بيتحقق في سنة")
    raise ValueError(f"نوع جدولة مش معروف: {kind}")


async def ensure_tables(session) -> None:
    from sqlalchemy import text

    for statement in SCHEMA:
        await session.execute(text(statement))
    await session.commit()


async def add(session, *, user_id: str, action: str, kind: str, expression: str,
              payload: str = "", channel: str = "", chat_id: str = "",
              timezone: str = "Africa/Cairo") -> dict:
    from sqlalchemy import text

    if kind not in KINDS:
        raise ValueError(f"نوع جدولة مش معروف: {kind}")
    if not str(action or "").strip():
        raise ValueError("مفيش أمر أتنفذه")
    when = next_run(kind, expression, timezone)
    row = await session.execute(
        text("INSERT INTO public.kemet_schedules "
             "(user_id, channel, chat_id, action, payload, kind, expression, timezone, next_run_at) "
             "VALUES (:user_id, :channel, :chat_id, :action, :payload, :kind, :expression, :timezone, :next) "
             "RETURNING id"),
        {"user_id": str(user_id), "channel": channel, "chat_id": chat_id,
         "action": action, "payload": payload, "kind": kind,
         "expression": str(expression), "timezone": timezone, "next": when},
    )
    schedule_id = int(row.scalar())
    await session.commit()
    return {"id": schedule_id, "kind": kind, "expression": str(expression),
            "next_run_at": when.isoformat(), "action": action}


async def listing(session, user_id: str) -> list[dict]:
    from sqlalchemy import text

    rows = await session.execute(
        text("SELECT id, action, kind, expression, timezone, next_run_at, enabled, run_count "
             "FROM public.kemet_schedules WHERE user_id = :user_id ORDER BY id"),
        {"user_id": str(user_id)},
    )
    return [{"id": int(r[0]), "action": r[1], "kind": r[2], "expression": r[3],
             "timezone": r[4], "next_run_at": r[5].isoformat() if r[5] else None,
             "enabled": bool(r[6]), "run_count": int(r[7])} for r in rows.fetchall()]


async def remove(session, user_id: str, schedule_id: int) -> bool:
    from sqlalchemy import text

    result = await session.execute(
        text("DELETE FROM public.kemet_schedules WHERE id = :id AND user_id = :user_id"),
        {"id": int(schedule_id), "user_id": str(user_id)},
    )
    await session.commit()
    return bool(result.rowcount)


async def set_enabled(session, user_id: str, schedule_id: int, enabled: bool) -> bool:
    from sqlalchemy import text

    result = await session.execute(
        text("UPDATE public.kemet_schedules SET enabled = :enabled "
             "WHERE id = :id AND user_id = :user_id"),
        {"enabled": bool(enabled), "id": int(schedule_id), "user_id": str(user_id)},
    )
    await session.commit()
    return bool(result.rowcount)


async def update(session, user_id: str, schedule_id: int, *,
                 expression: str | None = None, action: str | None = None,
                 timezone: str | None = None) -> bool:
    from sqlalchemy import text

    current = (await session.execute(
        text("SELECT kind, expression, timezone FROM public.kemet_schedules "
             "WHERE id = :id AND user_id = :user_id"),
        {"id": int(schedule_id), "user_id": str(user_id)},
    )).fetchone()
    if not current:
        return False
    kind = current[0]
    new_expression = expression if expression is not None else current[1]
    new_zone = timezone if timezone is not None else current[2]
    when = next_run(kind, new_expression, new_zone)
    await session.execute(
        text("UPDATE public.kemet_schedules SET expression = :expression, "
             "action = COALESCE(:action, action), timezone = :timezone, next_run_at = :next "
             "WHERE id = :id AND user_id = :user_id"),
        {"expression": new_expression, "action": action, "timezone": new_zone,
         "next": when, "id": int(schedule_id), "user_id": str(user_id)},
    )
    await session.commit()
    return True


async def history(session, user_id: str, schedule_id: int, limit: int = 10) -> list[dict]:
    from sqlalchemy import text

    rows = await session.execute(
        text("SELECT h.ran_at, h.status, h.note FROM public.kemet_schedule_history h "
             "JOIN public.kemet_schedules s ON s.id = h.schedule_id "
             "WHERE s.user_id = :user_id AND s.id = :id "
             "ORDER BY h.ran_at DESC LIMIT :limit"),
        {"user_id": str(user_id), "id": int(schedule_id), "limit": int(limit)},
    )
    return [{"ran_at": r[0].isoformat(), "status": r[1], "note": r[2]}
            for r in rows.fetchall()]


async def due(session, now: datetime | None = None) -> list[dict]:
    from sqlalchemy import text

    moment = now or datetime.now(_tz.utc)
    rows = await session.execute(
        text("SELECT id, user_id, channel, chat_id, action, payload, kind, expression, timezone "
             "FROM public.kemet_schedules "
             "WHERE enabled = true AND next_run_at IS NOT NULL AND next_run_at <= :now "
             "ORDER BY next_run_at LIMIT 50"),
        {"now": moment},
    )
    return [{"id": int(r[0]), "user_id": r[1], "channel": r[2], "chat_id": r[3],
             "action": r[4], "payload": r[5], "kind": r[6], "expression": r[7],
             "timezone": r[8]} for r in rows.fetchall()]


async def mark_ran(session, schedule_id: int, status: str = "ok", note: str = "") -> None:
    from sqlalchemy import text

    current = (await session.execute(
        text("SELECT kind, expression, timezone FROM public.kemet_schedules WHERE id = :id"),
        {"id": int(schedule_id)},
    )).fetchone()
    if not current:
        return
    kind, expression, zone = current
    following = next_run(kind, expression, zone) if kind in ("every_seconds", "cron_expr") else None
    await session.execute(
        text("UPDATE public.kemet_schedules SET last_run_at = now(), "
             "run_count = run_count + 1, next_run_at = CAST(:next AS timestamptz), "
             "enabled = CASE WHEN CAST(:next AS timestamptz) IS NULL "
             "THEN false ELSE enabled END WHERE id = :id"),
        {"next": following, "id": int(schedule_id)},
    )
    await session.execute(
        text("INSERT INTO public.kemet_schedule_history (schedule_id, status, note) "
             "VALUES (:id, :status, :note)"),
        {"id": int(schedule_id), "status": status, "note": note},
    )
    await session.commit()
