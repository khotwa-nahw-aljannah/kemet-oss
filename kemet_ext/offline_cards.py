"""بطاقات أوفلاين نصية (gemini batch 08 medium): قائمة علل ولماذا، بطاقات إعراب، خريطة مقارنة مذاهب
نصية، دفتر أخطاء بأكواد، تلخيص نهاية جلسة أوفلاين، بطاقات صرف، مصطلحات وتعريفات، أسئلة لزميل، مذكرة خطوات
الحل، مواضع الاشتباه، ملخص سطرين، وتدريب استخراج الفكرة.

بنود: ٧٦٦، ٧٦٧، ٧٦٨، ٧٧٠، ٧٧٣، ٧٧٤، ٧٧٥، ٧٧٨، ٧٧٩، ٧٨٠، ٧٨٤، ٧٨٥.
"""
from __future__ import annotations

import re

ERROR_CODE = re.compile(r"^E\d{1,4}$")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def save_for_offline(content: str, where: str = "الملاحظات") -> dict:
    """٧٦٦ وأخواتها: حفظ رسالة نصية قبل انقطاع الشبكة للمراجعة بلا نت."""
    c = _w(content)
    if not c:
        return {"ok": False, "reason": "الحفظ يحتاج محتوى نصيًا"}
    w = _w(where)
    if w not in ("الملاحظات", "المفضلة"):
        return {"ok": False, "reason": "مكان حفظ غير معروف", "known": ["الملاحظات", "المفضلة"]}
    return {"ok": True, "where": w, "words": len(c.split()),
            "plain_text": True, "no_network_needed": True}


def self_test_cover(answer: str = "") -> dict:
    """٧٦٦: اختبار بلا نت بتغطية الإجابة قبل قراءتها."""
    a = _w(answer)
    return {"ok": True, "answer_hidden": True, "reveal_after_attempt": True,
            "answer": a or None}


def parsing_cards(sentences) -> dict:
    """٧٦٧: جمل إعرابية قصيرة مع مفاتيحها في رسالة واحدة، ثم تصحيح عند العودة."""
    ss = _list(sentences)
    if not ss:
        return {"ok": False, "reason": "البطاقات تحتاج جملًا"}
    return {"ok": True, "sentences": ss, "one_message": True,
            "keys_included": True, "correct_after_reconnect": True}


def madhhab_text_map(issue: str, points_by_school) -> dict:
    """٧٦٨: جدول نصي مبسط يقارن المسألة بين المذاهب دون جداول رسومية."""
    i = _w(issue)
    if not i:
        return {"ok": False, "reason": "الخريطة تحتاج مسألة"}
    if not isinstance(points_by_school, dict) or len(points_by_school) < 2:
        return {"ok": False, "reason": "الخريطة تحتاج مذهبين على الأقل"}
    rows = []
    for school, pts in points_by_school.items():
        ps = _list(pts)
        if not ps:
            return {"ok": False, "reason": "كل مذهب يحتاج نقاطًا", "school": school}
        rows.append({"school": _w(school), "points": ps})
    return {"ok": True, "issue": i, "rows": rows, "plain_text_table": True,
            "no_heavy_table": True}


def error_code_log(entries) -> dict:
    """٧٧٠: دفتر أخطاء بأكواد موحدة (E1، E2) مع المادة والدرس."""
    rows = []
    for e in entries or []:
        if not isinstance(e, dict):
            continue
        code = _w(e.get("code"))
        material = _w(e.get("material"))
        lesson = _w(e.get("lesson"))
        desc = _w(e.get("description"))
        if not code:
            continue
        if not ERROR_CODE.match(code):
            return {"ok": False, "reason": "كود غير صالح", "code": code,
                    "example": "E1"}
        rows.append({"code": code, "material": material or None,
                     "lesson": lesson or None, "description": desc or None})
    if not rows:
        return {"ok": False, "reason": "الدفتر يحتاج أخطاء"}
    codes = [r["code"] for r in rows]
    return {"ok": True, "rows": rows,
            "duplicates": sorted({c for c in codes if codes.count(c) > 1}),
            "send_in_one_message": True}


def offline_session_note(done: str, stuck: str = "") -> dict:
    """٧٧٣: سطران في نهاية الجلسة الأوفلاين يُرسلان بعد عودة النت."""
    d = _w(done)
    if not d:
        return {"ok": False, "reason": "الملخص يحتاج ما أُنجز"}
    s = _w(stuck)
    return {"ok": True, "done": d, "stuck": s or None,
            "two_lines": True, "update_tracker_on_reconnect": True}


def morphology_cards(examples) -> dict:
    """٧٧٤: أمثلة صرفية محللة مع الوزن والتغيير الحاصل."""
    rows = []
    for ex in examples or []:
        if not isinstance(ex, dict):
            continue
        word = _w(ex.get("word"))
        if not word:
            continue
        rows.append({"word": word, "pattern": _w(ex.get("pattern")) or None,
                     "change": _w(ex.get("change")) or None})
    if not rows:
        return {"ok": False, "reason": "البطاقات تحتاج أمثلة"}
    incomplete = [r["word"] for r in rows if not (r["pattern"] and r["change"])]
    return {"ok": True, "cards": rows, "incomplete": incomplete,
            "self_test_offline": True}


def term_qa_pack(terms) -> dict:
    """٧٧٥: حزمة تعريفات بصيغة سؤال وجواب نصي."""
    rows = []
    for t in terms or []:
        if not isinstance(t, dict):
            continue
        term = _w(t.get("term"))
        definition = _w(t.get("definition"))
        if not term:
            continue
        rows.append({"question": f"ما تعريف {term}؟", "answer": definition or None})
    if not rows:
        return {"ok": False, "reason": "الحزمة تحتاج مصطلحات"}
    missing = [r["question"] for r in rows if not r["answer"]]
    return {"ok": True, "pack": rows, "missing_definitions": missing,
            "verify_after_reconnect": True}


def peer_questions(lesson: str, questions) -> dict:
    """٧٧٨: أسئلة مراجعة متبادلة مع إجابات مخفية أو مفصولة، وحسم المختلف بعد العودة."""
    l = _w(lesson)
    if not l:
        return {"ok": False, "reason": "الأسئلة تحتاج درسًا"}
    qs = []
    for q in questions or []:
        if isinstance(q, dict):
            text = _w(q.get("question"))
            ans = _w(q.get("answer"))
        else:
            text, ans = _w(q), ""
        if text:
            qs.append({"question": text, "answer": ans or None})
    if not qs:
        return {"ok": False, "reason": "الأسئلة تحتاج بنودًا"}
    return {"ok": True, "lesson": l, "questions": qs,
            "answers_hidden": True, "resolve_disagreements_after": True}


def solution_steps_template(kind: str, steps) -> dict:
    """٧٧٩: نموذج نصي لخطوات حل نوع من المسائل بلا أرقام جاهزة."""
    k = _w(kind)
    ss = _list(steps)
    if not k:
        return {"ok": False, "reason": "المذكرة تحتاج نوع المسألة"}
    if len(ss) < 2:
        return {"ok": False, "reason": "المذكرة تحتاج خطوتين على الأقل"}
    return {"ok": True, "kind": k, "steps": ss, "no_ready_numbers": True,
            "paper_reference": True}


def confusion_points(points) -> dict:
    """٧٨٠: الفروق الفاصلة بين المواضع المتشابهة في درس واحد."""
    rows = []
    for p in points or []:
        if not isinstance(p, dict):
            continue
        pair = _list(p.get("pair"))
        difference = _w(p.get("difference"))
        if len(pair) == 2:
            rows.append({"pair": pair, "difference": difference or None})
    if not rows:
        return {"ok": False, "reason": "القائمة تحتاج مواضع متشابهة"}
    missing = [r["pair"] for r in rows if not r["difference"]]
    return {"ok": True, "points": rows, "missing_difference": missing,
            "compare_with_book": True}


def two_line_summary(lesson: str, summary: str = "") -> dict:
    """٧٨٤: خلاصة من سطرين يكتبها الطالب وتُراجع بعد العودة."""
    l = _w(lesson)
    if not l:
        return {"ok": False, "reason": "الملخص يحتاج درسًا"}
    s = str(summary or "").strip()
    lines = [x for x in s.split("\n") if x.strip()]
    return {"ok": True, "lesson": l, "summary": s or None,
            "within_two_lines": (len(lines) <= 2) if s else None,
            "verify_after_reconnect": True}


def idea_extraction(paragraph: str, main_idea: str = "", sub_ideas=None) -> dict:
    """٧٨٥: الفكرة الرئيسية وفكرتان فرعيتان على الورق ثم تقييم بعد العودة."""
    p = _w(paragraph)
    if not p:
        return {"ok": False, "reason": "التدريب يحتاج فقرة"}
    m = _w(main_idea)
    subs = _list(sub_ideas)
    return {"ok": True, "paragraph": p, "main": m or None, "subs": subs,
            "needs_two_subs": len(subs) != 2, "grade_after_reconnect": True}
