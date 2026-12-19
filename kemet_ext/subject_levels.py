"""مستويات المواد العلمية والصرفية والبلاغية، وإشارة التبديل الفوري بين المستويات.

بنود دفعة ١٣ جيميناي (high): ١٥٨٦–١٥٩١.
"""
from __future__ import annotations

import re

SUBJECT_LEVELS = ("معنى", "شرط", "تطبيق")

SWITCH_OPTIONS = ("أبسط", "أعمق", "تطبيق")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def law_levels(meaning: str, symbols: str, conditions: str, application: str) -> dict:
    """١٥٨٦: معنى القانون ورموزه، ثم شروط تطبيقه، ثم تعويض متدرج."""
    parts = {"معنى": str(meaning or "").strip(), "رموز": str(symbols or "").strip(),
             "شرط": str(conditions or "").strip(), "تطبيق": str(application or "").strip()}
    missing = [k for k, v in parts.items() if not v]
    if missing:
        return {"ok": False, "reason": "جزء ناقص من القانون", "missing": missing}
    return {"ok": True, "levels": parts, "order": ["معنى", "شرط", "تطبيق"]}


def sarf_levels(weight: str, change: str, reason: str) -> dict:
    """١٥٨٨: الوزن والمادة، ثم خطوات التغيير، ثم العلة الصرفية."""
    if not str(weight or "").strip():
        return {"ok": False, "reason": "لا وزن بلا مادة"}
    parts = {"ميزان": str(weight).strip(), "تغيير": str(change or "").strip(),
             "تعليل": str(reason or "").strip()}
    missing = [k for k, v in parts.items() if not v]
    if missing:
        return {"ok": False, "reason": "مستوى ناقص", "missing": missing}
    return {"ok": True, "levels": parts, "order": ["ميزان", "تغيير", "تعليل"]}


def balagha_levels(style: str, purpose: str, effect: str) -> dict:
    """١٥٩٠: نوع الأسلوب، ثم غرضه في السياق، ثم أثره في المعنى."""
    if not str(style or "").strip():
        return {"ok": False, "reason": "لا أسلوب بلا نوع"}
    parts = {"أسلوب": str(style).strip(), "غرض": str(purpose or "").strip(),
             "أثر": str(effect or "").strip()}
    missing = [k for k, v in parts.items() if not v]
    if missing:
        return {"ok": False, "reason": "مستوى ناقص", "missing": missing}
    return {"ok": True, "levels": parts, "order": ["أسلوب", "غرض", "أثر"]}


def switch_hint() -> dict:
    """١٥٩١: إشارة في نهاية الشرح تتيح طلب مستوى آخر بأمر واحد."""
    return {"ok": True, "options": list(SWITCH_OPTIONS),
            "text": "تحب الشرح أبسط، ولا أعمق، ولا تطبيق؟ اكتب: أبسط / أعمق / تطبيق"}


def switch_level(text: str, requested: str) -> dict:
    """١٥٩١: نفس الفكرة تُعاد فورًا بالمستوى المختار دون مقدمات."""
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا شرح للتبديل"}
    want = str(requested or "").strip()
    if want not in SWITCH_OPTIONS:
        return {"ok": False, "reason": "اختيار غير معروف", "requested": want}
    return {"ok": True, "level": want, "text": str(text).strip(), "preamble": ""}
