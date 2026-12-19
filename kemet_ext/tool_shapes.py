"""شكل رد كل أداة ورسالة الخطأ اللي الطالب بيشوفها.

كل أداة في الكتالوج بتتنسب لعائلة حسب اسمها (list/search/get/create/send/update/delete/upload/export)
وعائلة كل أداة ليها حقول متوقعة، فمفيش رد «فاضي» بلا معنى. ورسائل الرفض بتتقال بالعربي
للطالب مع الاحتفاظ بالنص التقني في السجل.
"""
from __future__ import annotations

import re

# ---------------------------------------------------------------- عائلات الأدوات

FAMILIES = {
    "list": ("عناصر", ("items", "count")),
    "search": ("نتائج", ("items", "query", "count")),
    "get": ("عنصر واحد", ("item", "id")),
    "create": ("عنصر جديد", ("created", "id")),
    "send": ("إرسال", ("queued", "to")),
    "update": ("تعديل", ("updated", "id")),
    "delete": ("حذف", ("deleted", "id")),
    "upload": ("رفع", ("uploaded", "id")),
    "export": ("تصدير", ("exported", "format")),
    "other": ("عملية", ("ok", "action")),
}

_PREFIXES = (
    ("list_", "list"), ("search", "search"), ("query_", "search"), ("find", "search"),
    ("get_", "get"), ("read_", "get"), ("fetch", "get"),
    ("create", "create"), ("add", "create"), ("insert", "create"), ("new_", "create"),
    ("send", "send"), ("post", "send"), ("reply", "send"),
    ("update", "update"), ("set_", "update"), ("modify", "update"), ("edit", "update"),
    ("append", "update"),
    ("delete", "delete"), ("remove", "delete"), ("archive", "delete"),
    ("upload", "upload"), ("export", "export"), ("download", "export"),
    ("batch_get", "get"), ("batch_update", "update"), ("answer_", "send"),
    ("by_", "list"), ("categories", "list"), ("cancel_", "delete"),
    ("acknowledge", "update"), ("complete_", "update"), ("mark_", "update"),
)


def family_of(action: str) -> str:
    """عائلة الأداة من اسمها."""
    name = str(action or "").strip().lower()
    for prefix, family in _PREFIXES:
        if name.startswith(prefix):
            return family
    return "other"


def shape_of(action: str, payload: dict | None = None) -> dict:
    """الرد المتوقع لأداة، بالحقول اللي عائلتها بتضمنها."""
    family = family_of(action)
    label, fields = FAMILIES[family]
    data = {"mock": True, "action": action, "family": family, "label": label}
    for field in fields:
        if field in ("items", "results"):
            data[field] = []
        elif field == "count":
            data[field] = 0
        elif field == "query":
            data[field] = str((payload or {}).get("query") or "")
        elif field == "to":
            data[field] = str((payload or {}).get("to") or "")
        elif field == "format":
            data[field] = str((payload or {}).get("format") or "json")
        elif field == "action":
            data[field] = action
        else:
            data[field] = None
    if family in ("create", "send", "update", "delete", "upload", "export"):
        data["queued"] = True
        data["echo"] = dict(payload or {})
    return data


def families_covered(actions) -> dict:
    """تغطية العائلات على الكتالوج كله."""
    counts: dict[str, int] = {}
    for action in actions or []:
        counts[family_of(action)] = counts.get(family_of(action), 0) + 1
    unknown = counts.pop("other", 0)
    return {"counts": counts, "other": unknown, "total": sum(counts.values()) + unknown,
            "verdict": (f"{sum(counts.values())} أداة ليها عائلة معروفة، {unknown} بلا عائلة")}


# ---------------------------------------------------------------- رسائل الخطأ

_MESSAGES = (
    (r"write grant required", "الأداة دي بتكتب بيانات، ومحتاجة إذن كتابة منك الأول"),
    (r"outside this grant", "الأداة دي مش ضمن اللي سمحت بيه، افتح التفويض لو عايزها"),
    (r"grant is for", "التفويض اللي فتحته لخدمة تانية، مش للخدمة دي"),
    (r"no grant", "مفيش تفويض مفتوح للخدمة دي"),
    (r"expired|expire", "التفويض انتهت مدته، محتاج تجديده"),
    (r"no catalogued tool", "الأداة دي مش موجودة عندي — يمكن الاسم اتغير"),
    (r"no handler|has no handler", "الأداة موجودة بس مش موصولة عندي لسه"),
    (r"timeout|timed out", "الخدمة اتأخرت في الرد، جرّب تاني"),
    (r"rate|limit", "الخدمة رفضت لأن الطلبات كتير، استنى شوية"),
    (r"auth|permission|401|403", "الخدمة رفضت الدخول — محتاج تعيد ربط الحساب"),
)


def user_message(exc, *, service: str = "") -> dict:
    """رسالة عربية مفهومة للطالب + النص التقني محفوظ للسجل."""
    technical = str(exc)
    low = technical.lower()
    for pattern, message in _MESSAGES:
        if re.search(pattern, low):
            return {"message": message + (f" ({service})" if service else ""),
                    "technical": technical, "known": True}
    return {"message": "الخدمة مردّتش على الطلب، جرّب تاني بعد شوية"
                       + (f" ({service})" if service else ""),
            "technical": technical, "known": False}
