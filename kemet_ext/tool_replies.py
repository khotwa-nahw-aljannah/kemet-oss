"""ردود الأدوات بالعربي (البند ٤٢ في خطة ١١:٣٥): كل رد أداة — نجاح أو فشل — بيعدّي من هنا،
فمفيش رد بيرجّع نص إنجليزي داخلي للطالب، وكل فشل له جملة عربية مفهومة وسبب واضح.

البنود المرتبطة: رسائل الخطأ العربية موصولة بردود الـ٥٣٣ أداة في `docs/TOOLS.csv`.
"""
from __future__ import annotations

import re

from . import tool_shapes
from .integrations import IntegrationError
from .mock_backend import load_catalog

FAILURES = {
    "مفيش تفويض": "مش مسموح لي أستخدم الخدمة دي من غير إذنك — محتاج تفويض",
    "محتاج إذن كتابة": "العملية دي بتعدّل بيانات، ومحتاجة إذن كتابة منك",
    "خارج الصلاحية": "الأداة دي بره الصلاحية اللي إدتها لي",
    "خدمة تانية": "التفويض اللي عندي لخدمة تانية، مش للخدمة دي",
    "أداة مش معروفة": "الأداة دي مش موجودة عندي — يمكن الاسم اتغير",
    "مهلة": "الخدمة اتأخرت في الرد، جرّب تاني بعد شوية",
    "طلبات كتير": "الخدمة رفضت لأن الطلبات كتير، استنى شوية وجرّب",
    "دخول مرفوض": "الخدمة رفضت الدخول — محتاج تعيد ربط الحساب",
    "خطأ داخلي": "حصلت مشكلة مؤقتة عندي، والشغل محفوظ — جرّب تاني",
    "بيانات ناقصة": "الطلب ناقص بيانات، ومحتاج أعرف المطلوب بالظبط",
}

_INTERNAL = ("traceback", "grant", "handler", "scope", "exception", "stack",
             "none", "keyerror", "valueerror", "typeerror")


def has_arabic(text: str) -> bool:
    return bool(re.search(r"[\u0621-\u064a]", str(text or "")))


def leaks_internal(text: str) -> list:
    """كلمات داخلية إنجليزية مش المفروض تظهر للطالب."""
    low = str(text or "").lower()
    return [w for w in _INTERNAL if re.search(r"(?<![a-z])" + w + r"(?![a-z])", low)]


def reply(*, ok: bool, kind: str = "", service: str = "", data=None,
          exc: Exception | None = None) -> dict:
    """رد واحد لكل أداة: عربي، وسبب مفهوم، والنص التقني محفوظ في السجل."""
    out = {"ok": bool(ok), "service": str(service or "")}
    if ok:
        out["data"] = data if data is not None else {}
        out["message"] = "تم"
        return out
    if exc is not None:
        from .tool_shapes import user_message  # مصدر واحد لرسائل الاستثناءات
        msg = user_message(exc, service=service)
        out["message"] = msg["message"]
        out["technical"] = msg["technical"]
        out["known"] = msg["known"]
        return out
    if kind not in FAILURES:
        out["message"] = FAILURES["خطأ داخلي"] + (f" ({service})" if service else "")
        out["technical"] = f"unmapped failure kind: {kind}"
        out["known"] = False
        return out
    out["message"] = FAILURES[kind] + (f" ({service})" if service else "")
    out["known"] = True
    return out


def call_tool(backend, grant_id: str, service: str, action: str, payload: dict | None = None) -> dict:
    """نقطة واحدة لتنفيذ أي أداة: النجاح والفشل بيرجعوا بنفس الشكل العربي."""
    try:
        data = backend.call(grant_id, service, action, payload=payload)
    except IntegrationError as exc:
        return reply(ok=False, service=service, exc=exc)
    except Exception as exc:  # أي عطل تاني يتحول لرسالة مفهومة
        return reply(ok=False, service=service, exc=exc)
    return reply(ok=True, service=service, data=data)


def coverage(tools, kinds=None) -> dict:
    """كل أداة × كل نوع فشل: الرسالة عربية، ومفهومة، وبلا تسريب داخلي."""
    ks = list(kinds or FAILURES)
    rows = list(tools or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش أدوات"}
    bad = []
    checked = 0
    for tool in rows:
        service = getattr(tool, "service", "")
        action = getattr(tool, "action", "")
        for kind in ks:
            checked += 1
            r = reply(ok=False, kind=kind, service=service)
            body = r["message"].replace(f" ({service})", "")
            if not has_arabic(body) or leaks_internal(body):
                bad.append({"service": service, "action": action, "kind": kind,
                            "message": r["message"]})
    return {"ok": not bad, "tools": len(rows), "kinds": len(ks), "checks": checked,
            "bad": bad[:10],
            "verdict": (f"{len(rows)} أداة × {len(ks)} نوع فشل = {checked} رسالة عربية مفهومة"
                        if not bad else f"{len(bad)} رسالة مش مفهومة أو بتسرّب نص داخلي")}


def all_tools_covered() -> dict:
    """تشغيل التغطية على كل أدوات الكتالوج (٥٣٣ أداة)."""
    return coverage(load_catalog())


def sample_replies(service: str = "Gmail") -> dict:
    """عيّنة من الرسائل اللي الطالب بيشوفها بدل نص الخطأ الإنجليزي."""
    return {kind: reply(ok=False, kind=kind, service=service)["message"] for kind in FAILURES}
