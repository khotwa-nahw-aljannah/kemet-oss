"""`/why`: تفاصيل آخر مسار رد — للمطور وللمستخدم اللي بيسأل «ليه الرد ده؟»."""

from __future__ import annotations

_last: dict[str, dict] = {}


def remember(user_id, decision: dict) -> None:
    """بيدمج مش بيستبدل: المزوّد بيتسجل أول الدور، وبعده بتتسجل المصادر
    والإجابة. الاستبدال كان بيمسح المزوّد، فـ/api/why كان بيرجّع provider فاضي
    وآخر سطر مكتوب بس. (١٧ ديسمبر ٢٠٢٦ — التحقيق: remember كان بيستبدل.)
    """
    key = str(user_id or "")
    if not key:
        return
    entry = _last.setdefault(key, {})
    entry.update(dict(decision))


def forget(user_id) -> None:
    """بداية دور جديد: صفر العدّاد لنفس المستخدم عشان مفيش سطر قديم يفضل."""
    _last.pop(str(user_id or ""), None)


def last(user_id) -> dict:
    return dict(_last.get(str(user_id or "")) or {})


def reset() -> None:
    _last.clear()
