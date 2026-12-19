"""قاعدة المبادرة: مفيش رد بيخلص بـ«تحب أعمل إيه؟» في حاجة هو يقدر يعملها."""

from __future__ import annotations

import re

RULE = (
    "قاعدة المبادرة: لو الحاجة اللي هتقترحها تقدر تعملها بنفسك (جدولة، تعديل، ترتيب، "
    "بحث، تلخيص، حفظ)، اتعملها وارجع بقسيمة بما عملته — مش سؤال إذن. "
    "السؤال مسموح بس للأشياء اللي محتاجة أمر صريح: فلوس، إرسال لحد تاني، حذف.")

PERMISSION_END = re.compile(
    r"(تحب\s+(أ|ا)[^؟?]{0,40}|عا(يز|وز)ني\s*[^؟?]{0,40}|"
    r"أعملها\s*(لك)?|أكمّل\s*(فيها)?|هل\s+تحب\s+[^؟?]{0,40})\s*[؟?]\s*$")


def ends_with_permission_ask(reply: str) -> bool:
    body = str(reply or "").strip()
    if not body:
        return False
    return bool(PERMISSION_END.search(body[-160:]))


def flag(reply: str) -> dict | None:
    """None لو الرد خلص بقسيمة، وإلا ملاحظة إنه خلص بسؤال إذن."""
    if not ends_with_permission_ask(reply):
        return None
    return {"note": "الرد خلص بسؤال إذن في حاجة كيميت يقدر يعملها — "
                    "الأصل يعملها ويرجع بالنتيجة.",
            "rule": RULE}


# --- بوابة المبادرة: امتى كيميت يبتدي الكلام من نفسه -------------------------
#
# `app/initiative_worker.py` بيسأل البوابة دي قبل أي اقتراح. البوابة حتمية
# وبلا موديل وبلا شبكة: نفس الحالة بتدي نفس القرار، والاختبار بيشتغل من غير
# أي مزوّد. القواعد بالترتيب:
#
# 1. متوقف (المستخدم قافل المبادرة) → `not_enabled`.
# 2. ساعات الهدوء (بالليل) → `quiet_hours`.
# 3. جوه وقت مذاكرة → `study_time` (مفيش رسالة خارجة وقت المذاكرة).
# 4. عدّى السقف اليومي → `daily_cap`.
# 5. نفس الاقتراح اتقال قبل كده → `repeat` (بعد تطبيع الحروف والتشكيل).

from dataclasses import dataclass          # noqa: E402 - بعد الثوابت فوق
from datetime import datetime              # noqa: E402
from zoneinfo import ZoneInfo              # noqa: E402

from app.brain.repeat_detector import normalise_arabic   # noqa: E402

QUIET_START_HOUR = 22
QUIET_END_HOUR = 7
MAX_PER_DAY = 1

REASONS = ("ok", "not_enabled", "quiet_hours", "study_time", "daily_cap", "repeat")


@dataclass(frozen=True)
class Verdict:
    """قرار البوابة: السبب، ومنه يتعرف مسموح ولا ممنوع."""

    reason: str = "ok"

    @property
    def allowed(self) -> bool:
        return self.reason == "ok"

    @property
    def blocked(self) -> bool:
        return not self.allowed


def local_time(now: datetime, timezone: str = "Africa/Cairo") -> datetime:
    """الوقت المحلي للشخص — كل القرارات بتتحسب بساعته هو مش بساعة السيرفر."""
    moment = now
    zone = ZoneInfo(timezone)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=zone)
    return moment.astimezone(zone)


def in_window(hour: int, start: int, end: int) -> bool:
    """الساعة جوه نافذة [start, end) — وبتشتغل لو النافذة عدّت نص الليل."""
    if start == end:
        return False
    if start < end:
        return start <= hour < end
    return hour >= start or hour < end


def may_suggest(
    *,
    now: datetime,
    timezone: str = "Africa/Cairo",
    enabled: bool = True,
    sent_today: int = 0,
    last_sent_at: datetime | None = None,
    text: str = "",
    recent: "tuple[str, ...] | list[str]" = (),
    study_windows: "tuple[tuple[int, int], ...]" = (),
) -> Verdict:
    """هل ينفع كيميت يقترح دلوقتي؟"""
    if not enabled:
        return Verdict("not_enabled")
    moment = local_time(now, timezone)
    if in_window(moment.hour, QUIET_START_HOUR, QUIET_END_HOUR):
        return Verdict("quiet_hours")
    for window in study_windows or ():
        try:
            start, end = int(window[0]), int(window[1])
        except (TypeError, ValueError, IndexError):
            continue
        if in_window(moment.hour, start, end):
            return Verdict("study_time")
    if int(sent_today or 0) >= MAX_PER_DAY:
        return Verdict("daily_cap")
    wanted = normalise_arabic(text)
    if wanted:
        for earlier in recent or ():
            if normalise_arabic(earlier) == wanted:
                return Verdict("repeat")
    return Verdict("ok")
