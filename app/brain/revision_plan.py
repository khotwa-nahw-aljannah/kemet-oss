"""خطة المراجعة اليومية: تقسيم الوقت · قائمة الويك إند · تعويض الفايت.

البنود: #G-1764 أولوية المذاكرة · #G-1819 تمرين علاجي · «تعويض اليوم الفايت».
"""
from __future__ import annotations

BLOCK = 25  # دقايق لكل بلوك (بومودورو)


def day_plan(minutes: int, lessons: list[str]) -> list[dict]:
    """تقسيم اليوم لبلوكات على الدروس — بالتساوي، والباقي في بلوك أقصر."""
    minutes = int(minutes or 0)
    lessons = [str(item) for item in (lessons or []) if str(item).strip()]
    if minutes <= 0 or not lessons:
        return []
    blocks = max(1, minutes // BLOCK)
    if minutes < len(lessons) * 5:
        return [{"lesson": lessons[0], "minutes": minutes, "blocks": blocks,
                 "note": "الوقت أقل من إنه يتقسم على كل الدروس — ابدأ بالأول."}]
    share = minutes / len(lessons)
    return [{"lesson": lesson, "minutes": int(round(share)),
             "blocks": max(1, int(round(share / BLOCK)))} for lesson in lessons]


def weekend_list(records: list[dict], limit: int = 5) -> list[str]:
    """قائمة الويك إند: الدروس اللي أخطاؤها اتكررت."""
    counts: dict[str, int] = {}
    for record in records or []:
        lesson = str(record.get("lesson") or "")
        if lesson:
            counts[lesson] = counts.get(lesson, 0) + 1
    ordered = sorted(counts.items(), key=lambda pair: -pair[1])
    return [lesson for lesson, count in ordered if count >= 2][:limit]


def catch_up(missed_days: int, daily_minutes: int) -> dict:
    """تعويض أيام فايتة: مش بنضاعف اليوم كله — بنوزّع على أيام."""
    missed_days = max(0, int(missed_days or 0))
    daily_minutes = int(daily_minutes or 0)
    if missed_days == 0 or daily_minutes <= 0:
        return {"days": 0, "extra_minutes": 0, "note": ""}
    extra = min(daily_minutes, int(daily_minutes * 0.5))
    days = max(1, min(missed_days, 7))
    return {"days": days, "extra_minutes": extra,
            "note": f"زوّد {extra} دقيقة يوميًا لمدة {days} يوم بدل ما تحاول تعوّض "
                    "كل حاجة في يوم واحد."}
