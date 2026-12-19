"""تدريب المواد الأزهرية: المصطلح، السؤال المركب، جولة الوقت، صح وخطأ، ترتيب الخطوات،
الإعراب، الشاهد النحوي، الصرف والإعلال، تخريج الحديث، التجويد، البلاغة، تحليل النص
الأدبي، ومقارنة المذاهب.

بنود دفعة ٩ جيميناي (high): ٩٣٥–٩٥٤.
"""
from __future__ import annotations

IRAB_ORDER = ("الموقع", "الحكم", "العلامة", "السبب")

BALAGHA_ELEMENTS = ("النوع", "القرينة", "سر الجمال")

SARF_STEPS = ("الأصل", "القاعدة", "النتيجة")


def term_consistency(student_term: str, curriculum_terms) -> dict:
    """المصطلح اللي كتبه الطالب مقابل المصطلح المقرر (البند ٩٣٥)."""
    term = str(student_term or "").strip()
    approved = [str(t).strip() for t in (curriculum_terms or []) if str(t).strip()]
    if not term:
        return {"ok": False, "verdict": "الطالب مفيش مصطلح مكتوب"}
    if not approved:
        return {"ok": False, "verdict": "مفيش مصطلحات مقررة للمقارنة"}
    if term in approved:
        return {"ok": True, "term": term, "verdict": f"«{term}» هو المصطلح المقرر"}
    return {"ok": False, "term": term, "approved": approved,
            "hint": f"المقرر: {approved[0]}",
            "verdict": f"«{term}» مش المصطلح المقرر — التزم بـ«{approved[0]}»"}


def two_part_question(question: dict) -> dict:
    """السؤال ذو الشقين ينقسم قبل الكتابة ويتأكد الشقين في الإجابة (البند ٩٣٦)."""
    first = str(question.get("first") or "").strip()
    second = str(question.get("second") or "").strip()
    if not first or not second:
        return {"ok": False, "verdict": "السؤال مش مركب من شقين واضحين"}
    answer = question.get("answer") or {}
    missing = [name for name, key in (("الأول", "answer_first"), ("الثاني", "answer_second"))
               if not str(answer.get(key) or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "الإجابة ناقصة الشق " + "، ".join(missing)}
    return {"ok": True, "parts": 2, "verdict": "الشقين موجودين ومفصولين"}


def timed_round(items, seconds_per_item: int = 45) -> dict:
    """جولة متدرجة بوقت محدد: تجاوز المتعثر وعلّمه للرجوع (البند ٩٣٨)."""
    rows = list(items or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش أسئلة في الجولة"}
    if int(seconds_per_item) <= 0:
        return {"ok": False, "verdict": "الوقت المحدد غير صالح"}
    order = sorted(rows, key=lambda i: i.get("difficulty", 1))
    deferred = [i.get("id") for i in rows if i.get("stuck")]
    return {"ok": True, "order": [i.get("id") for i in order],
            "deferred": deferred, "seconds": int(seconds_per_item) * len(rows),
            "drill": "علّم على السؤال المتعثر وارجع له بعد المباشر",
            "verdict": f"{len(rows)} سؤال بوقت {int(seconds_per_item)} ثانية لكل واحد، و{len(deferred)} مؤجل"}


def true_false_answer(answer: dict) -> dict:
    """صح/خطأ لازم معاه تصويب أو تعليل (البند ٩٤١)."""
    verdict = str(answer.get("verdict") or "").strip()
    if verdict not in ("صح", "خطأ"):
        return {"ok": False, "verdict": "مفيش حكم صح أو خطأ صريح"}
    reason = str(answer.get("correction") or answer.get("reason") or "").strip()
    if not reason:
        return {"ok": False, "verdict": "الحكم من غير تصويب أو تعليل"}
    if len(reason.split()) > 25:
        return {"ok": False, "verdict": "التعليل طويل — جملة قصيرة أوضح"}
    return {"ok": True, "verdict": verdict, "reason": reason,
            "verdict_note": f"{verdict} + تعليل قصير"}


def step_order(steps) -> dict:
    """ترتيب خطوات الحل من المعطى للنتيجة وكشف الحلقة المفقودة (البند ٩٤٢)."""
    rows = list(steps or [])
    if len(rows) < 2:
        return {"ok": False, "verdict": "خطوة واحدة مش حل كامل"}
    numbers = [s.get("order") for s in rows]
    if sorted(numbers) != list(range(1, len(rows) + 1)):
        return {"ok": False, "orders": numbers,
                "verdict": "ترتيب الخطوات فيه تكرار أو فجوة — فيه حلقة مفقودة"}
    gaps = [s.get("id") for s in rows if not str(s.get("text") or "").strip()]
    if gaps:
        return {"ok": False, "empty": gaps, "verdict": "خطوة فاضية في التسلسل"}
    return {"ok": True, "steps": len(rows),
            "verdict": f"{len(rows)} خطوة مرتبة من المعطى للنتيجة"}


def irab_answer(parts) -> dict:
    """الإعراب بترتيب ثابت: الموقع والحكم والعلامة والسبب (البند ٩٤٣)."""
    rows = list(parts or [])
    names = [p.get("part") for p in rows]
    missing = [n for n in IRAB_ORDER[:3] if n not in names]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "ناقص في الإعراب: " + "، ".join(missing)}
    order = [n for n in names if n in IRAB_ORDER]
    expected = [n for n in IRAB_ORDER if n in names]
    if order != expected:
        return {"ok": False, "order": order, "expected": expected,
                "verdict": "ترتيب الإعراب مش مضبوط — الموقع ثم الحكم ثم العلامة"}
    return {"ok": True, "order": order, "verdict": "الإعراب بترتيب الموقع والحكم والعلامة"}


def witness_placement(witness: dict, answer: dict) -> dict:
    """الشاهد النحوي مربوط ببابه وموضعه، والإجابة تحدد محل الشاهد ووجه الاستشهاد (البند ٩٤٤)."""
    missing = [f for f in ("text", "bab", "position") if not str(witness.get(f) or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "الشاهد ناقص: " + "، ".join(missing)}
    place = str(answer.get("evidence_place") or "").strip()
    face = str(answer.get("evidence_face") or "").strip()
    if not place or not face:
        return {"ok": False, "verdict": "الإجابة مش محددة محل الشاهد ووجه الاستشهاد"}
    if len(face.split()) > 40:
        return {"ok": False, "verdict": "وجه الاستشهاد طويل — جملتين كفاية"}
    return {"ok": True, "bab": witness["bab"], "verdict": f"الشاهد في باب {witness['bab']} ومحله محدد"}


def sarf_change(word: dict) -> dict:
    """الصرف والإعلال: الأصل والقاعدة والنتيجة بترتيب مع سبب التغيير (البند ٩٤٥)."""
    missing = [k for k in SARF_STEPS if not str(word.get(k) or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "ناقص في التحليل الصرفي: " + "، ".join(missing)}
    if word.get("changed") and not str(word.get("reason") or "").strip():
        return {"ok": False, "verdict": "فيه تغيير صرفي من غير بيان سببه"}
    steps = [{"order": i + 1, "step": k, "value": word[k]} for i, k in enumerate(SARF_STEPS)]
    return {"ok": True, "steps": steps,
            "verdict": f"تحليل {word['الأصل']} → {word['النتيجة']} بخطوات مرتبة"}


def hadith_grading(answer: dict, curriculum: dict) -> dict:
    """تخريج الحديث وفق المقرر: المعنى والراوي والدرجة من غير تخمين (البند ٩٤٦)."""
    if not curriculum.get("grade"):
        return {"ok": False, "verdict": "مفيش درجة مقررة للحديث في المنهج — مفيش تصحيح"}
    missing = [k for k in ("meaning", "narrator", "grade") if not str(answer.get(k) or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "الإجابة ناقصة: " + "، ".join(missing)}
    if answer["grade"] != curriculum["grade"]:
        return {"ok": False, "given": answer["grade"], "expected": curriculum["grade"],
                "verdict": f"الدرجة المكتوبة «{answer['grade']}» والمقرر «{curriculum['grade']}»"}
    return {"ok": True, "grade": answer["grade"], "verdict": "المعنى والراوي والدرجة مطابقة للمقرر"}


def tajweed_rule(position: dict) -> dict:
    """حكم التجويد وحرفه وسببه في كل موضع (البند ٩٤٨)."""
    missing = [k for k in ("rule", "letter", "reason") if not str(position.get(k) or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "الموضع ناقص: " + "، ".join(missing)}
    return {"ok": True, "rule": position["rule"], "letter": position["letter"],
            "verdict": f"{position['rule']} في حرف {position['letter']} لسببه المسجل"}


def balagha_elements(answer: dict) -> dict:
    """الصورة البيانية: النوع والقرينة وسر الجمال (البند ٩٥٠)."""
    missing = [k for k in BALAGHA_ELEMENTS if not str(answer.get(k) or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "ناقص في البلاغة: " + "، ".join(missing)}
    return {"ok": True, "type": answer["النوع"],
            "verdict": f"{answer['النوع']} بقرينته وسر الجمال"}


def literary_analysis(analysis: dict) -> dict:
    """تحليل النص: الفكرة والعاطفة ودلالة الألفاظ بلغة موجزة (البند ٩٥٣)."""
    missing = [k for k in ("idea", "emotion", "diction") if not str(analysis.get(k) or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "التحليل ناقص: " + "، ".join(missing)}
    long_parts = [k for k in ("idea", "emotion") if len(str(analysis[k]).split()) > 60]
    if long_parts:
        return {"ok": False, "long": long_parts,
                "verdict": "التحليل مطوّل — المطلوب صياغة عربية موجزة"}
    return {"ok": True, "verdict": "الفكرة والعاطفة ودلالة الألفاظ مذكورة باختصار"}


def madhhab_comparison(rows, preferred: str = "") -> dict:
    """مقارنة الأقوال: قول كل مذهب ودليله والراجح حسب المقرر (البند ٩٥٤)."""
    entries = list(rows or [])
    if len(entries) < 2:
        return {"ok": False, "verdict": "المقارنة محتاجة مذهبين على الأقل"}
    gaps = []
    for entry in entries:
        missing = [k for k in ("madhhab", "قول", "دليل") if not str(entry.get(k) or "").strip()]
        if missing:
            gaps.append({"madhhab": entry.get("madhhab", "?"), "missing": missing})
    if gaps:
        return {"ok": False, "gaps": gaps,
                "verdict": f"{len(gaps)} مذهب ناقص القول أو الدليل"}
    if preferred and preferred not in [e["madhhab"] for e in entries]:
        return {"ok": False, "verdict": f"الراجح «{preferred}» مش من المذاهب المعروضة"}
    return {"ok": True, "madhhabs": [e["madhhab"] for e in entries], "preferred": preferred,
            "verdict": f"{len(entries)} مذاهب بأقوالها وأدلتها" + (f"، والراجح {preferred}" if preferred else "")}
