"""حل تعارض المزامنة: تصحيح دفعة الأوفلاين، منع تكرار الإرسال، استعادة موضع القراءة،
فصل النصوص عن الصور، تجميع التعديلات، اعتماد الأحدث زمنيًا، إبقاء النسخة البديلة،
دمج الخطة غير المتضاربة، مقارنة سطرين، شرح السبب بلغة يومية، عدم فقدان نسخة،
تجاهل التعارض الوهمي، اختيار رقمي بسيط، وإخفاء التفاصيل التقنية.

بنود دفعة ١٠ جيميناي (high): ١١٠٣–١١٥١.
"""
from __future__ import annotations

import re

PLAIN_REASONS = {
    "both_edited": "عدّلت نفس الحاجة في جهازين قبل ما المزامنة تحصل",
    "offline_then_online": "عدّلت وإنت أوفلاين، وفي تعديل تاني حصل بعد ما النت رجع",
    "same_question": "نفس السؤال اتعدّل من مكانين مختلفين",
}

HUMAN_TIME = {"latest": "التعديل الأخير", "offline": "النسخة المكتوبة أثناء انقطاع النت"}


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def grade_offline_batch(answers, key) -> dict:
    """تصحيح دفعة إجابات الأوفلاين عند عودة النت (البند ١١٠٣)."""
    rows = list(answers or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش إجابات محفوظة للتصحيح"}
    if not key:
        return {"ok": False, "verdict": "مفيش مفتاح إجابات — مفيش تصحيح من غير مصدر"}
    results = []
    for a in rows:
        qid = str(a.get("q"))
        correct = str(key.get(qid, "")).strip()
        if not correct:
            results.append({"q": a.get("q"), "state": "بدون مفتاح"})
            continue
        ok = _norm(a.get("answer", "")) == _norm(correct)
        results.append({"q": a.get("q"), "state": "صح" if ok else "غلط",
                        "note": "" if ok else "الصح: " + correct})
    graded = [r for r in results if r["state"] != "بدون مفتاح"]
    right = sum(1 for r in graded if r["state"] == "صح")
    return {"ok": bool(graded), "results": results, "right": right, "graded": len(graded),
            "verdict": (f"اتصححت {len(graded)} إجابة: {right} صح و{len(graded) - right} غلط"
                        if graded else "مفيش سؤال ليه مفتاح في الدفعة")}


def dedupe_submission(attempt_id: str, seen) -> dict:
    """منع تكرار إرسال نفس المحاولة عند بطء الشبكة (البند ١١٠٤)."""
    if not str(attempt_id or "").strip():
        return {"ok": False, "verdict": "المحاولة مالهاش معرّف — مش هقدر أمنع التكرار"}
    known = {str(s) for s in (seen or [])}
    if attempt_id in known:
        return {"ok": True, "duplicate": True,
                "verdict": "الإرسال ده مكرر — اتجاهل، والتأكيد الواحد كفاية"}
    return {"ok": True, "duplicate": False, "confirm": f"استُلمت المحاولة {attempt_id}",
            "verdict": "أول مرة تتبعت — اعتمدها"}


def save_resume_point(session) -> dict:
    """حفظ آخر موضع قراءة قبل الانقطاع (البند ١١٠٩)."""
    if not session:
        return {"ok": False, "verdict": "مفيش جلسة تحفظ"}
    lesson = str(session.get("lesson") or "").strip()
    pos = session.get("position")
    if not lesson or pos is None:
        return {"ok": False, "verdict": "محتاج اسم الدرس ورقم الموضع"}
    return {"ok": True, "point": {"lesson": lesson, "position": int(pos)},
            "verdict": f"محفوظ: {lesson} عند {int(pos)}"}


def resume_point(saved) -> dict:
    """استعادة نفس الموضع عند عودة الاتصال (البند ١١٠٩)."""
    if not saved or saved.get("position") is None:
        return {"ok": False, "verdict": "مفيش موضع محفوظ — البداية من أول الدرس"}
    return {"ok": True, "lesson": saved.get("lesson"), "position": int(saved["position"]),
            "verdict": f"ارجع لـ{saved.get('lesson')} عند {int(saved['position'])} بالظبط"}


def split_text_media_sync(items) -> dict:
    """مسار منفصل للنصوص والصور في المزامنة (البند ١١١٠)."""
    rows = list(items or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش عناصر للمزامنة"}
    text = [i for i in rows if str(i.get("kind", "text")) == "text"]
    media = [i for i in rows if str(i.get("kind", "text")) != "text"]
    return {"ok": True, "first": text, "later": media,
            "verdict": (f"النصوص ({len(text)}) الأول، والصور ({len(media)}) لما الشبكة تستقر"
                        if media else f"{len(text)} نص بس — مفيش صور تعطّل المزامنة")}


def coalesce_edits(edits) -> dict:
    """تجميع تعديلات نفس السؤال ورفع النسخة النهائية فقط (البند ١١١٤)."""
    rows = [e for e in (edits or []) if e.get("q") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش تعديلات"}
    latest = {}
    for e in rows:
        latest[str(e["q"])] = e
    final = list(latest.values())
    return {"ok": True, "final": final, "dropped": len(rows) - len(final),
            "verdict": (f"{len(final)} نسخة نهائية بس — {len(rows) - len(final)} محاولة وسيطة اتشالت"
                        if len(rows) > len(final) else "تعديل واحد لكل سؤال")}


def newest_wins(v1: dict, v2: dict) -> dict:
    """اعتماد الأحدث زمنيًا عند التعارض مع تنبيه قصير (البند ١١٢٢)."""
    t1, t2 = v1.get("ts"), v2.get("ts")
    if t1 is None or t2 is None:
        return {"ok": False, "verdict": "مفيش وقت تعديل لكل نسخة — مفيش اعتماد تلقائي"}
    if t1 == t2:
        return {"ok": False, "verdict": "النسختين بنفس الوقت — محتاج اختيار الطالب"}
    winner, loser = (v1, v2) if t1 > t2 else (v2, v1)
    return {"ok": True, "chosen": winner, "other": loser,
            "notice": "اعتمدت النسخة الأحدث زمنيًا، والنسخة التانية محفوظة لو تحب ترجعلها",
            "verdict": "النسخة الأحدث اتاعتمدت"}


def keep_alternative(chosen: dict, other: dict) -> dict:
    """إبقاء النسخة المستبعدة كبديل بنقرة واحدة (البند ١١٢٣)."""
    if not chosen or not other:
        return {"ok": False, "verdict": "مفيش نسختين للمقارنة"}
    summary = str(other.get("text", ""))[:80]
    return {"ok": True, "summary": summary, "restore_command": "استرجع البديل",
            "verdict": f"النسخة المستبعدة: «{summary}» — تقدر ترجعها بأمر واحد"}


def restore_alternative(alternative: dict) -> dict:
    """تنفيذ استعادة البديل فورًا (البند ١١٢٣)."""
    if not alternative or not str(alternative.get("text", "")).strip():
        return {"ok": False, "verdict": "مفيش بديل محفوظ للاستعادة"}
    return {"ok": True, "chosen": alternative, "verdict": "النسخة البديلة بقت المعتمدة"}


def merge_plan(local, remote) -> dict:
    """دمج مهام الخطة غير المتضاربة وعرض المتضارب بس (البند ١١٢٤)."""
    loc = {str(t.get("id")): t for t in (local or []) if t.get("id") is not None}
    rem = {str(t.get("id")): t for t in (remote or []) if t.get("id") is not None}
    merged = dict(rem)
    added = 0
    for k, t in loc.items():
        if k not in merged:
            merged[k] = t
            added += 1
    conflicts = [k for k in loc if k in rem and _norm(loc[k].get("text", "")) != _norm(rem[k].get("text", ""))]
    return {"ok": True, "merged": list(merged.values()), "added": added,
            "conflicts": conflicts,
            "verdict": (f"اتدمج {added} مهمة مستقلة، وفاضل {len(conflicts)} نقطة متضاربة"
                        if conflicts else f"اتدمج {added} مهمة ومفيش تعارض")}


def two_line_diff(a: dict, b: dict) -> dict:
    """مقارنة سطرين بين نسختين متعارضتين (البند ١١٢٦)."""
    ta, tb = _norm(a.get("text", "")).split(), _norm(b.get("text", "")).split()
    if not ta or not tb:
        return {"ok": False, "verdict": "إحدى النسختين فاضية"}
    only_a = [w for w in ta if w not in tb]
    only_b = [w for w in tb if w not in ta]
    if not only_a and not only_b:
        return {"ok": False, "verdict": "مفيش فرق جوهري — النسختين متطابقتين"}
    return {"ok": True, "line1": "في الأولى: " + (" ".join(only_a[:8]) or "مفيش زيادة"),
            "line2": "في التانية: " + (" ".join(only_b[:8]) or "مفيش زيادة"),
            "verdict": "الفرق الجوهري في سطرين"}


def explain_conflict_plainly(conflict: dict) -> dict:
    """شرح سبب التعارض بلغة يومية وما سيتغير بكل اختيار (البند ١١٢٩)."""
    kind = str((conflict or {}).get("kind") or "").strip()
    reason = PLAIN_REASONS.get(kind)
    if not reason:
        return {"ok": False, "verdict": "سبب التعارض مش معروف — مش هشرحه بالتخمين"}
    return {"ok": True, "reason": reason,
            "choice_a": "تاخد النسخة المكتوبة على الجهاز ده",
            "choice_b": "تاخد النسخة اللي جت من التاني",
            "verdict": f"السبب: {reason}"}


def hold_versions(v1: dict, v2: dict, confirmed: bool = False) -> dict:
    """الاحتفاظ بالنسختين لحد قرار الطالب (البند ١١٣١)."""
    if not v1 or not v2:
        return {"ok": False, "verdict": "مفيش نسختين محفوظتين"}
    if confirmed:
        return {"ok": True, "held": [], "verdict": "الطالب حسم — النسختين اتفضلوا للمعتمد"}
    return {"ok": True, "held": [v1, v2], "resurface": True,
            "verdict": "النسختين محفوظتين — لو خرجت أو النت قطع، هيتعرضوا تاني زي ما هما"}


def is_real_conflict(a: str, b: str) -> dict:
    """كشف التعارض الوهمي: نفس المحتوى بعد تجاهل المسافات والفواصل (البند ١١٣٧)."""
    if _norm(a) == _norm(b):
        return {"ok": True, "conflict": False,
                "verdict": "النسختين متطابقتين في المعنى — مفيش تعارض، ما تتعبش الطالب"}
    return {"ok": True, "conflict": True, "verdict": "في فرق حقيقي بين النسختين"}


def simple_choice_prompt(v1: dict, v2: dict) -> dict:
    """اختيار رقمي بسيط من سطر واحد للتعارض البسيط (البند ١١٤٥)."""
    if not v1 or not v2:
        return {"ok": False, "verdict": "مفيش نسختين"}
    return {"ok": True, "prompt": "اكتب ١ أو ٢",
            "options": {1: str(v1.get("text", ""))[:60], 2: str(v2.get("text", ""))[:60]},
            "verdict": "اختيار من سطر واحد — مفيش خطوات زيادة"}


def apply_choice(choice, v1: dict, v2: dict) -> dict:
    """تنفيذ الاختيار الرقمي فورًا (البند ١١٤٥)."""
    if str(choice).strip() not in ("1", "2", "١", "٢"):
        return {"ok": False, "verdict": "الاختيار لازم يكون ١ أو ٢"}
    idx = str(choice).strip() in ("1", "١")
    chosen = v1 if idx else v2
    if not chosen:
        return {"ok": False, "verdict": "النسخة المختارة مش موجودة"}
    return {"ok": True, "chosen": chosen, "verdict": "تم اعتماد اختيارك فورًا"}


def humanize_meta(meta) -> dict:
    """إخفاء المعرفات والطوابع الخام واستبدالها بوصف زمني بسيط (البند ١١٥١)."""
    rows = list(meta or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش بيانات وصفية"}
    out = []
    for m in rows:
        label = HUMAN_TIME.get(str(m.get("tag", "")), "نسخة")
        out.append({"label": label})
    return {"ok": True, "labels": out,
            "verdict": "الرسالة بقت بلا معرفات ولا توقيت خام: " + " / ".join(o["label"] for o in out)}
