"""فحص الأدوات الليلي: جولة واحدة بعد منتصف الليل، بحد زمني، ومش بتوقف حاجة.

القواعد (من مواصفة البند ٢):
- بعد منتصف الليل، مرة واحدة في اليوم.
- حد زمني أقصى للمهمة كلها (`NIGHTLY_MAX_SECONDS`، افتراضي ١٢٠ ثانية) — لو عدّت
  بنقطعها ونسجّل، ومش بنسيبها تاكل موارد الخدمة.
- مفيش أي نداء شبكة: حالات الدخان كلها دوال داخلية.
- أي فشل بيتسجل وبيرجع، والجولة بتاعت بكرة بتحاول تاني — مفيش تعطيل لأي حاجة.
- **مفعّلة افتراضيًا** (بموافقة أحمد على الجدولة)، وبتتقفل بـ`KEMET_NIGHTLY_HEALTH=0`.
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime as _dt
import json
import logging
import os

logger = logging.getLogger(__name__)

RUN_AFTER_HOUR = 3          # بعد ٣ الفجر محليًا


def enabled() -> bool:
    """مفعّلة إلا لو المتغيّر قايل 0/false/no صريح."""
    raw = os.environ.get("KEMET_NIGHTLY_HEALTH", "").strip().lower()
    return raw not in ("0", "false", "no", "off")


def max_seconds() -> float:
    try:
        value = float(os.environ.get("KEMET_NIGHTLY_MAX_SECONDS", "120"))
    except ValueError:
        return 120.0
    return value if value > 0 else 120.0


def due(now: _dt.datetime | None = None) -> bool:
    stamp = now or _dt.datetime.now()
    return stamp.hour >= RUN_AFTER_HOUR


_last_run_day: _dt.date | None = None


def reset() -> None:
    global _last_run_day
    _last_run_day = None


async def run_once(session, now: _dt.datetime | None = None) -> dict | None:
    """جولة واحدة لو مستحقة. بترجّع التقرير، أو None لو مش مستحقة/وقعت."""
    global _last_run_day
    stamp = now or _dt.datetime.now()
    if not due(stamp):
        return None
    if _last_run_day == stamp.date():
        return None
    from app import tool_health

    try:
        report = await asyncio.wait_for(tool_health.report(session), timeout=max_seconds())
    except asyncio.TimeoutError:
        logger.warning("nightly tool health timed out after %.0fs", max_seconds())
        _last_run_day = stamp.date()
        return {"ran": 0, "passed": 0, "failed": [], "disabled": [],
                "timed_out": True}
    except Exception as exc:  # noqa: BLE001 — الفحص الليلي مش بيوقف حاجة
        logger.warning("nightly tool health failed: %s", type(exc).__name__)
        _last_run_day = stamp.date()
        return None
    _last_run_day = stamp.date()
    print(json.dumps({"nightly_tool_health": report}, ensure_ascii=False), flush=True)
    return report


async def loop(stop: asyncio.Event, *, poll_seconds: float = 900.0) -> None:
    """حلقة خفيفة: بتسأل كل ربع ساعة «مستحقة؟» وبتنفّذ مرة واحدة في اليوم."""
    from app.db import SessionFactory

    while not stop.is_set():
        try:
            async with SessionFactory() as session:
                await run_once(session)
        except Exception as exc:  # noqa: BLE001 — الحلقة تفضل حيّة
            logger.warning("nightly loop pass failed: %s", type(exc).__name__)
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=poll_seconds)


def start() -> tuple[asyncio.Task, asyncio.Event] | None:
    if not enabled():
        return None
    stop = asyncio.Event()
    return asyncio.create_task(loop(stop)), stop


async def shutdown(handle: tuple[asyncio.Task, asyncio.Event] | None) -> None:
    if handle is None:
        return
    task, stop = handle
    stop.set()
    try:
        await asyncio.wait_for(task, timeout=5)
    except (asyncio.TimeoutError, Exception):
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task
