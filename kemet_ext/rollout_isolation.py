"""الإطلاق والحوادث والعزل النهائي: مؤشر جاهزية تعدد الطلاب، بوابة إطلاق تدريجي، مفتاح
إيقاف حساب منفرد، عودة الخدمة بعد الإيقاف، مقياس نطاق الحادث، أسباب العزل، أثر التحديث
على فئة، التخصيص الفردي، الإعدادات الموروثة خطأً، الخصوصية عند إعادة الاستخدام، عزل
العامل الخلفي، ملكية نتائج الأدوات، ملكية المهام المجدولة، اختلاط الرسائل الجماعية،
وشهادة استقلال الحسابات.

بنود دفعة ١٠ chatgpt (high): ١٣٢٨–١٣٤٧.
"""
from __future__ import annotations

import re


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


READINESS_CHECKS = ("عزل الجلسات", "عزل الذاكرة", "عزل الكاش", "ملكية الملفات",
                    "اختبار تسرب السياق", "شهادة الاستقلال")


def readiness(checks) -> dict:
    """مؤشر جاهزية تعدد الطلاب قبل فتح التسجيل العام (البند ١٣٢٨)."""
    passed = {_norm(c.get("name", "")) for c in (checks or []) if c.get("passed")}
    required = {_norm(r) for r in READINESS_CHECKS}
    missing = sorted(required - passed)
    score = round(100.0 * len(required & passed) / len(required), 1)
    return {"ok": not missing, "score": score, "missing": missing,
            "verdict": (f"جاهزية {score}% — ينفع التسجيل العام" if not missing
                        else f"جاهزية {score}% — ناقص: " + "، ".join(missing))}


def gradual_rollout(percent: float, cohort: int, max_step: float = 25.0) -> dict:
    """بوابة إطلاق تدريجي: ممنوع تعريض الكل لإصدار جديد مرة واحدة (البند ١٣٢٩)."""
    percent = float(percent)
    if not 0 < percent <= 100:
        return {"ok": False, "verdict": "نسبة الإطلاق لازم تكون بين ١ و١٠٠"}
    if percent > float(max_step):
        return {"ok": False, "blocked": True, "max_step": float(max_step),
                "verdict": f"خطوة {percent:g}% أكبر من الحد {float(max_step):g}% — قسّمها"}
    exposed = max(1, int(round(int(cohort) * percent / 100.0)))
    return {"ok": True, "percent": percent, "exposed": exposed,
            "verdict": f"{exposed} من {cohort} طالب في الخطوة دي"}


def kill_switch(student_id: str, action: str) -> dict:
    """مفتاح إيقاف حساب منفرد من غير تعطيل الجميع (البند ١٣٣٠)."""
    sid = str(student_id or "").strip()
    if not sid:
        return {"ok": False, "verdict": "مفيش حساب محدد"}
    if str(action) not in ("إيقاف", "تشغيل"):
        return {"ok": False, "verdict": "الإجراء لازم يكون إيقاف أو تشغيل"}
    return {"ok": True, "student_id": sid, "action": action, "others_affected": 0,
            "verdict": f"{action} الحساب {sid} بس — باقي الطلاب مكملين"}


def recovery_check(gate: dict) -> dict:
    """مراجع عودة الخدمة بعد الإيقاف (البند ١٣٣٢)."""
    if not gate:
        return {"ok": False, "verdict": "مفيش بوابة إيقاف"}
    if not gate.get("cause_fixed"):
        return {"ok": False, "blocked": True,
                "verdict": "السبب لسه موجود — ما نرجّعش الحساب للعمل"}
    if not gate.get("verified"):
        return {"ok": False, "verdict": "مفيش تحقق بعد الإصلاح — العودة مش مثبتة"}
    return {"ok": True, "verdict": "السبب اتصلّح واتحقق منه — ينفع ترجع الخدمة"}


def incident_scope(affected) -> dict:
    """مقياس نطاق الحادث: كام طالب اتأثر فعلاً (البند ١٣٣٣)."""
    rows = [a for a in (affected or []) if str(a.get("student") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش بيانات تأثر"}
    students = {str(a["student"]) for a in rows}
    reasons = {}
    for a in rows:
        key = str(a.get("reason") or "غير محدد")
        reasons[key] = reasons.get(key, 0) + 1
    return {"ok": True, "students": len(students), "events": len(rows), "reasons": reasons,
            "verdict": f"الحادث مسّ {len(students)} طالب في {len(rows)} حدث"}


def isolation_reason(block: dict) -> dict:
    """مراجع أسباب العزل: سبب واضح لكل منع (البند ١٣٣٦)."""
    if not block:
        return {"ok": False, "verdict": "مفيش منع محدد"}
    reason = str(block.get("reason") or "").strip()
    if not reason:
        return {"ok": False, "verdict": "منع بلا سبب — الطالب مش هيفهم ليه"}
    if len(reason) > 200:
        return {"ok": False, "verdict": "السبب طويل — يتلخص في جملة واحدة للطالب"}
    return {"ok": True, "reason": reason,
            "verdict": f"المنع مبرر: {reason}"}


def update_impact(before, after, cohort) -> dict:
    """كاشف أثر تحديث تقني على فئة محددة (البند ١٣٣٨)."""
    rows = [c for c in (cohort or []) if str(c.get("student") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش فئة للمقارنة"}
    changed = [c for c in rows if c.get("before") != c.get("after")]
    share = round(100.0 * len(changed) / len(rows), 1)
    return {"ok": True, "changed": len(changed), "share": share,
            "alert": share >= 30.0,
            "verdict": (f"{len(changed)} من {len(rows)} ({share}%) اتأثروا بالتحديث"
                        + (" — يتوقف الإطلاق" if share >= 30.0 else ""))}


def personalization_scope(change: dict) -> dict:
    """مراجع التخصيص الفردي: تخصيص طالب ما يغيّرش الافتراضي للباقي (البند ١٣٤٠)."""
    if not change:
        return {"ok": False, "verdict": "مفيش تغيير"}
    scope = str(change.get("scope") or "").strip()
    if scope == "طالب":
        return {"ok": True, "affects_default": False,
                "verdict": "تخصيص فردي — الافتراضي لباقي الطلاب زي ما هو"}
    if scope == "عام":
        return {"ok": True, "affects_default": True, "needs_review": True,
                "verdict": "تغيير عام — لازم مراجعة لأنه بيغيّر الافتراضي للكل"}
    return {"ok": False, "verdict": "نطاق غير معروف"}


def inherited_settings(new_student: dict) -> dict:
    """كاشف الإعدادات الموروثة خطأً من حساب سابق (البند ١٣٤١)."""
    if not new_student:
        return {"ok": False, "verdict": "مفيش حساب جديد"}
    inherited = [k for k, v in new_student.items()
                 if k in ("settings", "memories", "progress", "answers") and v]
    if inherited:
        return {"ok": False, "blocked": True, "inherited": inherited,
                "verdict": "الحساب الجديد ورث بيانات من حساب سابق: " + "، ".join(inherited)}
    return {"ok": True, "verdict": "الحساب الجديد نضيف — مفيش وراثة"}


def reuse_privacy(component: dict) -> dict:
    """مراجع الخصوصية عند إعادة استخدام مكوّن برمجي (البند ١٣٤٢)."""
    if not component:
        return {"ok": False, "verdict": "مفيش مكوّن"}
    if component.get("keeps_state"):
        return {"ok": False, "blocked": True,
                "verdict": "المكوّن بيحتفظ بحالة طالب سابق — يتفرّغ قبل إعادة الاستخدام"}
    return {"ok": True, "verdict": "المكوّن بلا حالة محفوظة — آمن لإعادة الاستخدام"}


def worker_isolation(worker: dict) -> dict:
    """مراجع العزل في العامل الخلفي: مفيش سياق طالب سابق (البند ١٣٤٣)."""
    if not worker:
        return {"ok": False, "verdict": "مفيش عامل"}
    leftover = [k for k in ("last_student", "last_context", "last_payload") if worker.get(k)]
    if leftover:
        return {"ok": False, "blocked": True, "leftover": leftover,
                "verdict": "العامل محتفظ بسياق طلب سابق: " + "، ".join(leftover)}
    return {"ok": True, "verdict": "العامل نضيف لكل طلب"}


def tool_result_owner(result: dict, requester: str) -> dict:
    """مراجع ملكية نتائج الأدوات الخارجية (البند ١٣٤٤)."""
    owner = str((result or {}).get("requester") or "").strip()
    if not owner:
        return {"ok": False, "blocked": True,
                "verdict": "نتيجة أداة بلا صاحب — ما ترجعش لحد"}
    if _norm(owner) != _norm(str(requester or "")):
        return {"ok": False, "blocked": True, "owner": owner,
                "verdict": f"النتيجة اتعملت لـ{owner} مش لـ{requester}"}
    return {"ok": True, "verdict": "النتيجة بترجع لصاحب الطلب"}


def scheduled_task_owner(task: dict, conversation_owner: str) -> dict:
    """مراجع ملكية المهام المجدولة داخل المحادثة الصح (البند ١٣٤٥)."""
    owner = str((task or {}).get("owner") or "").strip()
    if not owner:
        return {"ok": False, "blocked": True, "verdict": "المهمة بلا مالك — ما تتنفذش"}
    if _norm(owner) != _norm(str(conversation_owner or "")):
        return {"ok": False, "blocked": True,
                "verdict": f"المهمة بتاعة {owner} ومحادثة التنفيذ بتاعة {conversation_owner}"}
    return {"ok": True, "verdict": "المهمة بتتنفذ في محادثة صاحبها"}


def group_message_check(recipients, audience) -> dict:
    """اختبار اختلاط الرسائل الجماعية (البند ١٣٤٦)."""
    got = {str(r) for r in (recipients or [])}
    want = {str(a) for a in (audience or [])}
    if not want:
        return {"ok": False, "verdict": "مفيش جمهور محدد للرسالة"}
    extra = sorted(got - want)
    missing = sorted(want - got)
    return {"ok": not extra and not missing, "extra": extra, "missing": missing,
            "verdict": (f"{len(extra)} مستلم برّه الجمهور و{len(missing)} ناقص — ممنوع الإرسال"
                        if extra or missing else "كل المستلمين جوه الجمهور المحدد")}


def isolation_certificate(checks) -> dict:
    """شهادة استقلال حسابات الطلاب (البند ١٣٤٧)."""
    rows = [c for c in (checks or []) if str(c.get("name") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش فحوصات للشهادة"}
    failed = [str(c["name"]) for c in rows if not c.get("passed")]
    if failed:
        return {"ok": False, "issued": False, "failed": failed,
                "verdict": "الشهادة مرفوضة — فشل: " + "، ".join(failed)}
    return {"ok": True, "issued": True, "passed": len(rows),
            "verdict": f"شهادة استقلال الحسابات صادرة على {len(rows)} فحص ناجح"}
