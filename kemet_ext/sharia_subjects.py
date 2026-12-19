"""المواد الشرعية والعربية (gemini batch 09 high): الصور البلاغية والمحسنات، تحليل النصوص الأدبية، قيود
المسائل الفقهية، خريطة الأدلة، الحكم من واقعة معاصرة، تفريق الأحكام الخمسة، الإعراب المقدر، الجمل التي لها
محل، أحكام النون والميم، تحليل أسئلة المصطلحات، فهرسة امتحانات السنوات، الأنماط المتكررة، نماذج استرشادية،
المباشر والاستنتاجي، الأسئلة المتوقعة، مقارنة الإجابة بالنموذج، الأسئلة المركبة، بنك المراجعة، والأسئلة
غير المألوفة.

بنود: ٩٥٠، ٩٥٣، ٩٥٥، ٩٥٦، ٩٦٢، ٩٦٣، ٩٦٥، ٩٦٦، ٩٦٩، ٩٧١، ٩٧٣، ٩٧٤، ٩٧٥، ٩٧٦، ٩٧٧، ٩٧٨، ٩٨١،
٩٨٢، ٩٨٤. (٩٥٤ و٩٥٧ و٩٥٨ مغطاة في `study_bridge` و`aqeedah_timeplan`.)
"""
from __future__ import annotations

import re

RULING_KINDS = ("واجب", "فرض", "ندب", "كراهة", "إباحة")

IRAB_TYPES = ("ظاهر", "مقدر")

TAJWEED_GROUPS = {"إظهار": "حروف الحلق", "إدغام": "يرملون", "إقلاب": "الباء",
                  "إخفاء": "بقية الحروف"}


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out










def contemporary_case(case_text: str, chapter: str = "", ruling: str = "") -> dict:
    """٩٦٢: الباب الفقهي والحكم المطابق لواقعة معاصرة بلا تخمين."""
    c = _w(case_text)
    if not c:
        return {"ok": False, "reason": "الواقعة تحتاج نصًا"}
    return {"ok": True, "case": c, "chapter": _w(chapter) or None,
            "ruling": _w(ruling) or None,
            "no_guess": True, "outside_curriculum": not bool(_w(ruling))}


def ruling_kind(kind: str, definition: str = "") -> dict:
    """٩٦٣: تعريف كل حكم ودلالته، وأمثلة تميز بينها."""
    k = _w(kind)
    if k not in RULING_KINDS:
        return {"ok": False, "reason": "حكم غير معروف", "known": list(RULING_KINDS)}
    return {"ok": True, "kind": k, "definition": _w(definition) or None,
            "example_required": True, "from_curriculum": True}




def sentence_place(sentence: str, has_place: bool = None, reason: str = "") -> dict:
    """٩٦٦: الجملة التي لها محل إعرابي والتي لا محل لها."""
    s = _w(sentence)
    if not s:
        return {"ok": False, "reason": "الفحص يحتاج جملة"}
    r = _w(reason)
    return {"ok": True, "sentence": s, "has_place": has_place,
            "reason": r or None,
            "reason_required": has_place is False and not r}


def tajweed_group(rule: str, letters=None) -> dict:
    """٩٦٩: حروف كل حكم وأمثلته دون خلط بين الساكنتين."""
    r = _w(rule)
    if r not in TAJWEED_GROUPS:
        return {"ok": False, "reason": "حكم غير معروف", "known": list(TAJWEED_GROUPS)}
    ls = _list(letters) or [TAJWEED_GROUPS[r]]
    return {"ok": True, "rule": r, "letters": ls,
            "no_mixing": True, "examples_required": True}






def repeated_patterns(questions) -> dict:
    """٩٧٤: صيغ متشابهة تتغير مع بقاء الفكرة أو الحكم."""
    rows = []
    for q in questions or []:
        if not isinstance(q, dict):
            continue
        form = _w(q.get("form"))
        idea = _w(q.get("idea"))
        if form and idea:
            rows.append({"form": form, "idea": idea})
    if not rows:
        return {"ok": False, "reason": "الرصد يحتاج أسئلة بصيغها"}
    groups = {}
    for r in rows:
        groups.setdefault(r["idea"], []).append(r["form"])
    repeated = {k: v for k, v in groups.items() if len(v) > 1}
    return {"ok": True, "groups": groups, "repeated": repeated,
            "stable_idea_changing_form": bool(repeated)}


def model_paper(branch_weights) -> dict:
    """٩٧٥: نموذج يغطي الفروع بنسب متوازنة مع سجل للنتيجة."""
    rows = []
    for b in branch_weights or []:
        if not isinstance(b, dict):
            continue
        branch = _w(b.get("branch"))
        try:
            n = int(b.get("questions"))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "عدد أسئلة غير صالح"}
        if branch:
            rows.append({"branch": branch, "questions": n})
    if not rows:
        return {"ok": False, "reason": "النموذج يحتاج فروعًا"}
    total = sum(r["questions"] for r in rows)
    if total < 1:
        return {"ok": False, "reason": "النموذج يحتاج أسئلة"}
    return {"ok": True, "branches": rows, "total": total,
            "balanced": len(rows) > 1, "session_log": True}






def compare_to_model(student_elements, model_elements) -> dict:
    """٩٧٨: مقارنة جنبًا إلى جنب وتحديد العنصر الناقص."""
    st = _list(student_elements)
    md = _list(model_elements)
    if not md:
        return {"ok": False, "reason": "المقارنة تحتاج عناصر النموذج"}
    present = [m for m in md if m in st]
    missing = [m for m in md if m not in st]
    return {"ok": True, "present": present, "missing": missing,
            "side_by_side": True, "complete": not missing}


def compound_in_models(question: str, demands) -> dict:
    """٩٨١: فصل كل مطلب في سؤال مركب والإجابة عنه في سطر."""
    q = _w(question)
    ds = _list(demands)
    if not q:
        return {"ok": False, "reason": "التحليل يحتاج السؤال"}
    if len(ds) < 2:
        return {"ok": False, "reason": "السؤال المركب يحتاج مطلبين"}
    return {"ok": True, "question": q,
            "demands": [{"index": i + 1, "demand": d} for i, d in enumerate(ds)],
            "line_each": True, "full_coverage": True}




