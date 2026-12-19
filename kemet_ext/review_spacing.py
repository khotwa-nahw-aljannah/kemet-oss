"""فواصل المراجعة: معامل لكل مادة، ساعة المراجعة المدرسية، فواصل النص الحرفي والتعريفات والقواعد
الشرطية والشواهد والقوانين والمراحل، المفاهيم متعددة الأجزاء، أول استرجاع، الاسترجاع الناقص، وأثر
نجاح التخمين.

بنود دفعة ١٥ chatgpt (high): ١٩٤٦–١٩٦٢.
"""
from __future__ import annotations

import re

ITEM_KINDS = ("نص حرفي", "معنى")

BASE_INTERVAL = {"نص حرفي": 1.0, "معنى": 1.4}

ACTIVITIES = ("فتح الدرس", "قراءة", "استرجاع")

LAW_PARTS = ("الصيغة", "الرموز", "الوحدات", "شروط التطبيق")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _minutes(clock: str) -> int:
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", str(clock or "").strip())
    if not m:
        raise ValueError("وقت غير صالح")
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 23 or mi > 59:
        raise ValueError("وقت غير صالح")
    return h * 60 + mi


def subject_factor(material: str, results: list, current: float = 1.0) -> dict:
    """١٩٤٦: معامل تباعد لكل مادة يُحدَّث وحده بعد كل استرجاع."""
    if not str(material or "").strip():
        return {"ok": False, "reason": "المعامل يحتاج اسم المادة"}
    try:
        factor = float(current)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "معامل غير صالح"}
    if factor <= 0:
        return {"ok": False, "reason": "معامل غير صالح"}
    try:
        scores = [float(r) for r in (results or [])]
    except (TypeError, ValueError):
        return {"ok": False, "reason": "نتائج غير صالحة"}
    if any(not 0 <= s <= 100 for s in scores):
        return {"ok": False, "reason": "نتيجة خارج النطاق"}
    if not scores:
        return {"ok": True, "material": str(material).strip(), "factor": factor,
                "updated": False, "affects_other_materials": False}
    avg = sum(scores) / len(scores)
    new = round(factor * (1.15 if avg >= 80 else (1.0 if avg >= 60 else 0.8)), 2)
    return {"ok": True, "material": str(material).strip(), "factor": new,
            "updated": True, "affects_other_materials": False}


def busy_periods(periods: list, candidate: str) -> dict:
    """١٩٤٧: فترات المدرسة والدروس تُستبعد، والعنصر يُنقل لأقرب فترة متاحة."""
    try:
        cand = _minutes(candidate)
    except ValueError:
        return {"ok": False, "reason": "وقت غير صالح", "candidate": candidate}
    blocked = []
    for p in periods or []:
        if not isinstance(p, dict):
            continue
        try:
            start, end = _minutes(p.get("start")), _minutes(p.get("end"))
        except ValueError:
            return {"ok": False, "reason": "فترة انشغال غير صالحة"}
        if end <= start:
            return {"ok": False, "reason": "فترة انشغال غير صالحة"}
        blocked.append((start, end))
    clash = any(s <= cand < e for s, e in blocked)
    if not clash:
        return {"ok": True, "allowed": True, "time": candidate, "moved": False}
    latest = max(e for s, e in blocked if s <= cand < e)
    moved = f"{latest // 60:02d}:{latest % 60:02d}"
    return {"ok": True, "allowed": False, "time": moved, "moved": True}


def item_kind(kind: str) -> dict:
    """١٩٤٨: النص الحرفي يُجدول بنتيجة استرجاع ألفاظه."""
    k = str(kind or "").strip()
    if k not in ITEM_KINDS:
        return {"ok": False, "reason": "نوع عنصر غير معروف", "kind": k}
    return {"ok": True, "kind": k, "base_days": BASE_INTERVAL[k],
            "verbatim": k == "نص حرفي"}


def definition_keys(definition: str, keys: list) -> dict:
    """١٩٤٩: الكلمات الجوهرية تُقاس منفصلة عن بقية الصياغة."""
    d = str(definition or "").strip()
    if not d:
        return {"ok": False, "reason": "التعريف يحتاج نصه"}
    clean = [str(k).strip() for k in (keys or []) if str(k).strip()]
    if not clean:
        return {"ok": False, "reason": "لا كلمات جوهرية محددة"}
    missing = [k for k in clean if _norm(k) not in _norm(d)]
    if missing:
        return {"ok": False, "reason": "كلمات جوهرية غير موجودة في التعريف", "missing": missing}
    return {"ok": True, "definition": d, "keys": clean,
            "separate_scoring": True}


def conditional_rule(rule: str, condition: str, exception: str = "") -> dict:
    """١٩٥٠: القاعدة وشرطها وحدة مترابطة، والشرط يُختبر وحده."""
    if not str(rule or "").strip() or not str(condition or "").strip():
        return {"ok": False, "reason": "الوحدة تحتاج القاعدة وشرطها"}
    return {"ok": True, "unit": {"rule": str(rule).strip(),
                                 "condition": str(condition).strip(),
                                 "exception": str(exception or "").strip() or None},
            "test_condition_separately": True}


def evidence_link(shahid: str, wajh: str) -> dict:
    """١٩٥١: الشاهد مربوط بوجه الاستدلال، ولكل منهما نتيجة."""
    if not str(shahid or "").strip() or not str(wajh or "").strip():
        return {"ok": False, "reason": "الربط يحتاج الشاهد ووجه الاستدلال"}
    return {"ok": True, "shahid": str(shahid).strip(), "wajh": str(wajh).strip(),
            "two_results": ["استدعاء الشاهد", "تحديد وجه الاستدلال"]}


def law_card(formula: str, symbols: str, units: str, conditions: str) -> dict:
    """١٩٥٣: بطاقة القانون مقسمة، ولكل جزء موعده مع اختبار كامل دوري."""
    parts = {"الصيغة": str(formula or "").strip(), "الرموز": str(symbols or "").strip(),
             "الوحدات": str(units or "").strip(), "شروط التطبيق": str(conditions or "").strip()}
    missing = [k for k, v in parts.items() if not v]
    if missing:
        return {"ok": False, "reason": "جزء ناقص من بطاقة القانون", "missing": missing}
    return {"ok": True, "parts": parts, "independent_dates": True,
            "full_test_periodically": True}


def stages_order(stages: list, recalled: list) -> dict:
    """١٩٥٥: صحة ترتيب المراحل من استرجاع غير معروض."""
    correct = [str(s).strip() for s in (stages or []) if str(s).strip()]
    got = [str(s).strip() for s in (recalled or []) if str(s).strip()]
    if len(correct) < 2:
        return {"ok": False, "reason": "المراحل تحتاج مرحلتين على الأقل"}
    if not got:
        return {"ok": False, "reason": "لا استرجاع مسجل"}
    order_ok = [_norm(a) == _norm(b) for a, b in zip(correct, got)]
    return {"ok": True, "order_correct": all(order_ok) and len(got) == len(correct),
            "wrong_positions": [n for n, ok in enumerate(order_ok, 1) if not ok]}


def multi_part_concept(parts: list, recalled: list) -> dict:
    """١٩٥٦: موعد المراجعة من أضعف عنصر لا من العنصر الذي تذكره الطالب."""
    required = [str(p).strip() for p in (parts or []) if str(p).strip()]
    if not required:
        return {"ok": False, "reason": "المفهوم يحتاج عناصره اللازمة"}
    got = [_norm(r) for r in (recalled or []) if str(r).strip()]
    missing = [p for p in required if _norm(p) not in got]
    return {"ok": True, "missing": missing, "weakest_first": True,
            "schedule_from": missing[0] if missing else None}


def reading_is_not_review(activity: str) -> dict:
    """١٩٦٠: فتح الدرس أو قراءته ليس مراجعة ناجحة."""
    a = str(activity or "").strip()
    if a not in ACTIVITIES:
        return {"ok": False, "reason": "نشاط غير معروف", "activity": a}
    return {"ok": True, "activity": a, "counts_as_review": a == "استرجاع",
            "starts_schedule": a == "استرجاع"}


def partial_retrieval(answer: str, required: list) -> dict:
    """١٩٦١: الجزء الغائب يُعاد جدولته بدل إعادة الدرس كله."""
    a = str(answer or "").strip()
    if not a:
        return {"ok": False, "reason": "لا إجابة بلا نص"}
    req = [str(r).strip() for r in (required or []) if str(r).strip()]
    if not req:
        return {"ok": False, "reason": "لا عناصر معتمدة للإجابة"}
    missing = [r for r in req if _norm(r) not in _norm(a)]
    return {"ok": True, "missing": missing, "reschedule": missing,
            "repeat_whole_lesson": False}


def guess_penalty(correct: bool, confidence: float) -> dict:
    """١٩٦٢: التخمين منخفض الثقة لا ينال فاصل الإجابة المستقرة."""
    try:
        c = float(confidence)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "ثقة غير صالحة"}
    if not 0 <= c <= 1:
        return {"ok": False, "reason": "ثقة خارج النطاق"}
    stable = bool(correct) and c >= 0.7
    return {"ok": True, "correct": bool(correct), "confidence": c,
            "long_interval": stable, "guess": bool(correct) and c < 0.5}
