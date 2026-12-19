"""جسور المذاكرة (TOP-50: ٤٤–٥٠): بطاقة مراجعة ورقية بكود استرجاع، شرح بديل أبسط تحت الضغط، مطابقة
المنهج، فهرس المتون الأزهرية، ومقارنة المذاهب الفقهية.

بنود TOP-50: ٧٦٤ و٩٠١ (gemini batch 08)، ١ (chatgpt batch 01)، ١ و٢ (gemini batch 01).

تنبيه مصدر: ملفات batch 01 غير موجودة في `/downloads`، فنطاق البنود الثلاثة الأخيرة (مطابقة المنهج،
فهرس المتون، مقارنة المذاهب) مأخوذ من عناوينها فقط، ومحتاج مراجعة عند توفر نص خطواتها.
"""
from __future__ import annotations

import re

CODE_PATTERN = re.compile(r"^#[A-Z]{2,4}-[A-Z]?\d{1,4}$")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def paper_review_card(code: str, point: str = "") -> dict:
    """٧٦٤: بطاقة ورقية صغيرة بكود نصي ونقطة عالقة."""
    c = _w(code)
    if not c:
        return {"ok": False, "reason": "البطاقة تحتاج كودًا"}
    if not CODE_PATTERN.match(c):
        return {"ok": False, "reason": "صيغة الكود غير صحيحة", "example": "#AZ-N12"}
    return {"ok": True, "code": c, "point": _w(point) or None,
            "printable": True, "small_card": True}


def retrieve_by_code(code: str, registry: dict = None) -> dict:
    """٧٦٤ (تكملة): الكود يُرسل نصًا بعد عودة النت فيستدعي خطوات الحل والشرح."""
    c = _w(code)
    if not c:
        return {"ok": False, "reason": "الاستدعاء يحتاج كودًا"}
    if not CODE_PATTERN.match(c):
        return {"ok": False, "reason": "صيغة الكود غير صحيحة", "example": "#AZ-N12"}
    if not isinstance(registry, dict):
        return {"ok": True, "code": c, "found": None, "ask_registry": True}
    entry = registry.get(c)
    if not entry:
        return {"ok": True, "code": c, "found": False,
                "message": "الكود غير مسجَّل"}
    return {"ok": True, "code": c, "found": True, "entry": entry,
            "steps_and_explanation": True}


def simpler_explanation(text: str, max_words: int = 25) -> dict:
    """٩٠١: شرح بديل أبسط يركز على المعنى الجوهري عند عدم الفهم تحت الضغط."""
    t = _w(text)
    if not t:
        return {"ok": False, "reason": "التبسيط يحتاج شرحًا"}
    try:
        m = int(max_words)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "حد الكلمات غير صالح"}
    if m < 5:
        return {"ok": False, "reason": "حد الكلمات صغير جدًا"}
    words = t.split()
    return {"ok": True, "original_words": len(words), "max_words": m,
            "drop_examples": True, "core_meaning_only": True,
            "needs_shortening": len(words) > m}


def curriculum_match(question: str, grade: str = "", stream: str = "", subject: str = "",
                     chapter: str = "", approved_answer: str = "") -> dict:
    """١ (chatgpt batch 01): ربط السؤال بالصف والشعبة والمادة والباب، والإجابة المعتمدة من المنهج،
    ورفض خلط المناهج."""
    q = _w(question)
    if not q:
        return {"ok": False, "reason": "المطابقة تحتاج سؤالًا"}
    identity = {"grade": _w(grade), "stream": _w(stream), "subject": _w(subject),
                "chapter": _w(chapter)}
    missing = [k for k, v in identity.items() if not v]
    if missing:
        return {"ok": False, "reason": "هوية السؤال ناقصة", "missing": missing,
                "ask_identity": True}
    ans = _w(approved_answer)
    return {"ok": True, "question": q, "identity": identity,
            "approved_answer": ans or None, "ask_approved": not bool(ans),
            "reject_mixed_curricula": True, "outside_curriculum": not bool(ans)}


def reject_mixed_curricula(first: dict, second: dict) -> dict:
    """١ (تكملة): رفض خلط المناهج المختلفة داخل الجواب نفسه."""
    if not isinstance(first, dict) or not isinstance(second, dict):
        return {"ok": False, "reason": "الفحص يحتاج منهجين للمقارنة"}
    keys = ("grade", "stream", "subject")
    diff = [k for k in keys if _w(first.get(k)) and _w(second.get(k))
            and _w(first.get(k)) != _w(second.get(k))]
    return {"ok": True, "differences": diff, "mixed": bool(diff),
            "refuse": bool(diff)}


def matn_index(rule: str, matn_text: str = "", explanation: str = "",
               reference: str = "") -> dict:
    """١ (gemini batch 01): ربط قاعدة السؤال بنص المتن المقرر، وعرض الشرح المختصر مع الإحالة لرقم
    الباب أو البيت."""
    r = _w(rule)
    if not r:
        return {"ok": False, "reason": "الفهرس يحتاج قاعدة السؤال"}
    text = _w(matn_text)
    ref = _w(reference)
    if not text:
        return {"ok": False, "reason": "الفهرس يحتاج نص المتن المقرر", "ask_matn": True}
    return {"ok": True, "rule": r, "matn": text,
            "explanation": _w(explanation) or None,
            "reference": ref or None,
            "needs_reference": not bool(ref),
            "from_prescribed_matn": True}


def madhhab_compare(issue: str, student_school: str = "", positions=None) -> dict:
    """٢ (gemini batch 01): تحديد المسألة والمذهب المطلوب، وعرض الحكم والدليل والفرق الجوهري مع بقية
    المذاهب."""
    i = _w(issue)
    if not i:
        return {"ok": False, "reason": "المقارنة تحتاج مسألة"}
    school = _w(student_school)
    rows = []
    for p in positions or []:
        if isinstance(p, dict):
            name = _w(p.get("school"))
            ruling = _w(p.get("ruling"))
            evidence = _w(p.get("evidence"))
        else:
            name, ruling, evidence = "", _w(p), ""
        if not (name or ruling):
            continue
        rows.append({"school": name or None, "ruling": ruling or None,
                     "evidence": evidence or None})
    if len(rows) < 2:
        return {"ok": False, "reason": "المقارنة تحتاج مذهبين على الأقل"}
    if school and school not in [r["school"] for r in rows]:
        return {"ok": False, "reason": "مذهب الطالب غير موجود في المواقف", "school": school}
    others = [r for r in rows if r["school"] != school]
    return {"ok": True, "issue": i, "student_school": school or None,
            "positions": rows, "others": others,
            "show_ruling_evidence_difference": True, "no_personal_tarjih": True}
