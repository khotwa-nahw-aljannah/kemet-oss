"""حماية جلسة المذاكرة: كتم الإشعارات ووضع الهاتف، نوافذ تفقد الرسائل، فصل هاتف المذاكرة عن التصفح،
الضوضاء المحيطة، نقطة العودة بعد المقاطعة، تأجيل الروابط الجانبية، تقليل الاعتماد على الهاتف، حماية
الدقائق الأولى، والتوقف عند الانجراف.

بنود دفعة ١٥ جيميناي (high): ١٨٧٢–١٨٩٢.
"""
from __future__ import annotations

import re

DRIFT_REASONS = ("فضول", "إشعار", "سؤال عابر", "بحث عن مرجع", "تعب", "إحباط")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _int(value, label: str, minimum: int = 0) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if n < minimum:
        raise ValueError(f"{label} غير صالح")
    return n


def session_guard(minutes, do_not_disturb: bool, phone_away: bool, check_after: str = "") -> dict:
    """١٨٧٢: كتم الإشعارات، الهاتف بعيد، ووقت محدد لتفقد الرسائل بعد الجلسة."""
    try:
        m = _int(minutes, "مدة الجلسة", 5)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "minutes": m,
            "notifications_muted": bool(do_not_disturb),
            "phone_out_of_reach": bool(phone_away),
            "check_after": str(check_after or "").strip() or None,
            "ready": bool(do_not_disturb) and bool(phone_away)}


def message_windows(windows: list) -> dict:
    """١٨٧٣: أوقات محددة لفتح الرسائل، والرد الموجز ثم العودة."""
    clean = []
    for w in windows or []:
        s = str(w).strip()
        if re.fullmatch(r"\d{1,2}:\d{2}", s):
            clean.append(s)
        elif s:
            return {"ok": False, "reason": "وقت نافذة غير صالح", "window": s}
    if not clean:
        return {"ok": False, "reason": "لا نوافذ تفقد محددة"}
    return {"ok": True, "windows": clean, "check_inside_windows_only": True,
            "reply_brief": True}


def phone_purpose(purpose: str) -> dict:
    """١٨٧٤: غرض الهاتف في سطر واحد، وإغلاق التطبيقات بعد إنهائه."""
    p = str(purpose or "").strip()
    if not p:
        return {"ok": False, "reason": "لا فتح للهاتف بلا غرض مكتوب"}
    return {"ok": True, "purpose": p, "close_side_apps": True,
            "paper_first": True}


def noise_plan(noise_level: str, location: str = "") -> dict:
    """١٨٧٦: مكان أهدأ وعزل بسيط، ومهام قصيرة عند الضوضاء المتقطعة."""
    level = str(noise_level or "").strip()
    if level not in ("هادئة", "متقطعة", "عالية"):
        return {"ok": False, "reason": "مستوى ضوضاء غير معروف", "level": level}
    return {"ok": True, "noise": level, "location": str(location or "").strip() or None,
            "short_tasks": level != "هادئة",
            "simple_isolation": level == "عالية"}


def resume_point(marker: str = "", last_idea: str = "") -> dict:
    """١٨٧٨: علامة قبل الاستجابة للمقاطعة، والعودة لنفس الموضع."""
    m = str(marker or "").strip()
    if not m:
        return {"ok": False, "reason": "المقاطعة تحتاج علامة موضع"}
    return {"ok": True, "marker": m, "last_idea": str(last_idea or "").strip() or None,
            "return_to_same_place": True}


def defer_link(link: str, important: bool) -> dict:
    """١٨٨١: الروابط الجانبية تُؤجل، والمهم يُحفظ سريعًا بلا فتح."""
    l = str(link or "").strip()
    if not l:
        return {"ok": False, "reason": "لا رابط بلا نص"}
    return {"ok": True, "link": l, "saved_for_later": bool(important),
            "opened_now": False}


def phone_distance(zone: str, checkpoints: list = None) -> dict:
    """١٨٨٦: الهاتف خارج مجال النظر، ونقاط محددة فقط للتفقد."""
    z = str(zone or "").strip()
    if z not in ("بعيد", "قريب"):
        return {"ok": False, "reason": "موضع هاتف غير معروف", "zone": z}
    points = [str(c).strip() for c in (checkpoints or []) if str(c).strip()]
    return {"ok": True, "zone": z, "checkpoints": points,
            "out_of_sight": z == "بعيد"}


def first_minutes(target_app: str, closed_after: bool) -> dict:
    """١٨٩٠: دخول مباشر للتطبيق المطلوب وإغلاق فوري بعده."""
    t = str(target_app or "").strip()
    if not t:
        return {"ok": False, "reason": "الهدف يحتاج التطبيق أو الملف"}
    return {"ok": True, "target": t, "avoid_home_screen": True,
            "closed_after": bool(closed_after)}


def drift_stop(reason: str, returned: bool, logged: bool = False) -> dict:
    """١٨٩٢: إغلاق فوري بلا لوم، عودة لخطوة قصيرة، وتدوين سبب الانجراف."""
    r = str(reason or "").strip()
    if r not in DRIFT_REASONS:
        return {"ok": False, "reason": "سبب انجراف غير معروف", "reason_given": r}
    return {"ok": True, "reason": r, "returned": bool(returned),
            "logged": bool(logged), "self_blame": False}
