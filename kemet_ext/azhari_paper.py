"""مهارات ورقة الامتحان الأزهرية (gemini batch 09 high): فروع المادة داخل كراسة واحدة، عداد النقاط
الفرعية، حدود الطول المقالي، الإجباري مقابل الاختياري، الأسئلة المدمجة، توزيع الدرجات، التعليل المتعدد،
مكان الإجابة، أركان الإجابة الشرعية، تعارض الإجابتين، الاستخراج من نص، اتساق المصطلح، الشقان، سرعة
الانتقال، صح وخطأ مع التصويب، توحيد عرض الخطوات، مسار الإعراب، التوجيه النحوي، الصرف والإعلال، تخريج
الحديث، وأحكام التجويد.

البند ٩١٣ (خريطة ترويسة الكراسة) **blocked**: يحتاج صورة من بنك الأصول المرفق غير المتوفر.
بنود: ٩١٤، ٩١٥، ٩١٨، ٩٢١، ٩٢٣، ٩٢٥، ٩٢٦، ٩٢٨، ٩٢٩، ٩٣١، ٩٣٤، ٩٣٥، ٩٣٦، ٩٣٨، ٩٤١، ٩٤٢، ٩٤٣،
٩٤٤، ٩٤٥، ٩٤٦، ٩٤٨.
"""
from __future__ import annotations

import re

SHARIA_ELEMENTS = ("الحكم", "الدليل", "الاستثناء", "القيد")

IRAB_ORDER = ("الموقع", "الحكم", "العلامة", "السبب")

TAJWEED_ASPECTS = ("الحكم", "الحرف", "السبب")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out








def mandatory_or_optional(question: str, mode: str = "") -> dict:
    """٩٢١: هل المطلوب كل النقاط أم عدد محدد؟"""
    q = _w(question)
    if not q:
        return {"ok": False, "reason": "التمييز يحتاج صيغة السؤال"}
    m = _w(mode)
    if m and m not in ("إجباري", "اختياري"):
        return {"ok": False, "reason": "نمط غير معروف", "known": ["إجباري", "اختياري"]}
    if not m:
        hints = ("اختر", "أجب عن", "من")
        guess = "اختياري" if any(h in q for h in hints) else "إجباري"
        return {"ok": True, "question": q, "suggested": guess,
                "read_header_first": True}
    return {"ok": True, "question": q, "mode": m, "read_header_first": True}
















def term_consistency(student_term: str, curriculum_term: str = "") -> dict:
    """٩٣٥: الالتزام بالمصطلح المقرر وتجنب الترادف غير الدقيق."""
    s = _w(student_term)
    if not s:
        return {"ok": False, "reason": "الفحص يحتاج مصطلح الطالب"}
    c = _w(curriculum_term)
    if not c:
        return {"ok": True, "student": s, "ask_curriculum_term": True}
    return {"ok": True, "student": s, "curriculum": c, "matches": s == c,
            "warn_synonym": s != c}


def two_part_question(question: str, parts=None) -> dict:
    """٩٣٦: تقسيم السؤال المركب إلى شقين ومراجعة وجودهما."""
    q = _w(question)
    if not q:
        return {"ok": False, "reason": "التقسيم يحتاج السؤال"}
    ps = _list(parts)
    if len(ps) != 2:
        return {"ok": False, "reason": "السؤال المركب يحتاج شقين", "count": len(ps)}
    return {"ok": True, "question": q, "parts": ps,
            "separate_clearly": True, "check_both_present": True}




def true_false_with_fix(verdict: str, fix: str = "") -> dict:
    """٩٤١: الحكم أولًا ثم التصويب أو التعليل في جملة قصيرة."""
    v = _w(verdict)
    if v not in ("صح", "خطأ"):
        return {"ok": False, "reason": "الحكم يجب أن يكون صح أو خطأ"}
    f = _w(fix)
    return {"ok": True, "verdict": v, "fix": f or None,
            "verdict_first": True, "fix_needed": v == "خطأ" and not bool(f)}












def tajweed_application(verse: str, positions) -> dict:
    """٩٤٨: الحكم والحرف والسبب في كل موضع تجويدي."""
    v = _w(verse)
    if not v:
        return {"ok": False, "reason": "التطبيق يحتاج آية مقررة"}
    rows = []
    for p in positions or []:
        if not isinstance(p, dict):
            continue
        word = _w(p.get("word"))
        if not word:
            continue
        rows.append({"word": word, "rule": _w(p.get("rule")) or None,
                     "letter": _w(p.get("letter")) or None,
                     "reason": _w(p.get("reason")) or None})
    if not rows:
        return {"ok": False, "reason": "التطبيق يحتاج مواضع"}
    incomplete = [r["word"] for r in rows
                  if not (r["rule"] and r["letter"] and r["reason"])]
    return {"ok": True, "verse": v, "positions": rows,
            "incomplete": incomplete, "aspects": list(TAJWEED_ASPECTS)}


ORDINALS = ("الأول", "الثاني", "الثالث", "الرابع", "الخامس")


def answer_header_drill(questions, answers=None, template: str = "السؤال {number} - {branch}:") -> dict:
    """٩٢٢: قالب رأس إجابة + تدريب يبدأ فيه الطالب كل إجابة بعنوان فرعي.

    الخطوة الأولى قالب جاهز مثل «السؤال الأول - أ:»، والثانية تمرين على أسئلة
    والطالب يبدأ كل إجابة بالعنوان. من غير أسئلة مفيش تدريب — الدالة تطلبها.
    """
    items = []
    for i, q in enumerate(questions or []):
        if isinstance(q, dict):
            num = _w(q.get("number") or q.get("num") or "")
            branch = _w(q.get("branch") or q.get("part") or "")
            text = _w(q.get("question") or q.get("text") or "")
        else:
            num, branch, text = "", "", _w(q)
        if not num:
            num = ORDINALS[i] if i < len(ORDINALS) else str(i + 1)
        if not branch:
            branch = "أ"
        header = template.format(number=num, branch=branch)
        items.append({"number": num, "branch": branch, "header": header, "question": text})
    if not items:
        return {"ok": False, "reason": "محتاج الأسئلة اللي هيتدرب عليها الأول"}
    if answers is not None:
        given = list(answers or [])
        if len(given) != len(items):
            return {"ok": False, "reason": "عدد الإجابات لازم يساوي عدد الأسئلة"}
        checked = []
        for it, ans in zip(items, given):
            a = _w(ans)
            started = a.startswith(it["header"]) or a.startswith(it["header"].rstrip(":"))
            checked.append({**it, "started_with_header": started,
                            "fix": None if started else "ابدأ الإجابة بـ " + it["header"]})
        missing = [c for c in checked if not c["started_with_header"]]
        return {"ok": not missing, "drill": checked, "template": template,
                "verdict": ("كل إجابة بدأت بعنوانها" if not missing
                            else f"{len(missing)} إجابة بدأت من غير عنوان")}
    return {"ok": True, "template": template, "drill": items,
            "rule": "عنوان قصير في أول سطر قبل أي كلام",
            "verdict": f"قالب جاهز و{len(items)} أسئلة للتمرين"}
