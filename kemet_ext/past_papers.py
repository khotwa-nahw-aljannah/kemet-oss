"""نماذج الامتحانات السابقة: الفهرسة حسب الباب والدرس، الأنماط المتكررة، النموذج
الاسترشادي المتوازن، المباشر والاستنتاجي، الأسئلة المتوقعة من نقاط الضعف، المقارنة
بنموذج الإجابة، الأسئلة المركبة، بنك المراجعة من الأخطاء، الأسئلة غير المألوفة،
الدقة مقابل السرعة، الفهم العميق، الكلمات المفصلية، تصنيف نوع الخطأ، واستخراج
القيود من نص السؤال.

بنود دفعة ٩ (high): ٩٧٣–٩٩٣.
"""
from __future__ import annotations

import re

PIVOTAL = {
    "اشترط": "اذكر الشرط الذي لا يصح الحكم بدونه",
    "قيد": "اذكر القيد الذي يحدّ الحكم ويضيّق دائرته",
    "استثنى": "اذكر المستثنى منه والمستثنى والحكم بعدهما",
    "فرّق": "اذكر الفرق في نقطتين على الأقل بين الطرفين",
    "علّق": "اذكر العلة أو وجه الارتباط لا الحكم وحده",
    "بيّن": "وضّح بالتفصيل لا بالعنوان",
    "وازن": "اذكر وجه الشبه ووجه الاختلاف معًا",
    "لماذا": "اذكر السبب لا النتيجة وحدها",
    "مثال": "اذكر مثالًا صحيحًا مطابقًا للقاعدة",
}

DEMAND_VERBS = ("اذكر", "علل", "قارن", "وضح", "عدد", "بين", "بيّن", "فرق", "وازن",
                "استخرج", "اكتب", "اضرب", "مثل", "حلل", "فسر", "اذكر مثالا")

ERROR_TYPES = ("نسيان معلومة", "خلط بين متشابهين", "خطأ قراءة السؤال")

# أفعال الطلب هي الصياغة مش الفكرة، فبتتشال قبل مقارنة الأنماط
DEMAND_SET = {"اذكر", "علل", "قارن", "وضح", "عدد", "بين", "بي", "فرق", "وازن",
              "استخرج", "اكتب", "اضرب", "مثل", "حلل", "فسر"}

CONSTRAINT_MARKERS = ("بشرط", "إذا", "اذا", "في حال", "عند", "مع وجود", "بدون",
                      "إلا", "الا", "غير أن", "ما عدا", "حال كون", "بعد أن")


def _norm(text: str) -> str:
    """تطبيع للمقارنة: بدون تشكيل ولا علامات ترقيم ولا مسافات زائدة."""
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def index_past_papers(papers, lessons=None) -> dict:
    """فهرسة أسئلة الامتحانات السابقة حسب الباب والدرس (البند ٩٧٣)."""
    rows = []
    for p in papers or []:
        for q in (p.get("questions") or []):
            rows.append({"year": p.get("year"), "chapter": q.get("chapter", ""),
                         "lesson": q.get("lesson", ""), "text": q.get("text", "")})
    unplaced = [r for r in rows if not r["chapter"] or not r["lesson"]]
    index = {}
    for r in rows:
        if not r["chapter"] or not r["lesson"]:
            continue
        index.setdefault((r["chapter"], r["lesson"]), []).append(r)
    if not rows:
        return {"ok": False, "verdict": "مفيش أسئلة سابقة مفهرسة"}
    filtered = None
    if lessons:
        wanted = {_norm(x) for x in lessons}
        filtered = [r for r in rows if _norm(r["lesson"]) in wanted]
    return {"ok": not unplaced, "total": len(rows), "indexed": len(rows) - len(unplaced),
            "unplaced": unplaced, "by_lesson": {f"{c} / {l}": len(v) for (c, l), v in index.items()},
            "single_lesson": filtered,
            "verdict": (f"{len(rows) - len(unplaced)} سؤال مفهرس على {len(index)} درس"
                        if not unplaced else
                        f"{len(unplaced)} سؤال لسه مش مربوط بباب ودرس")}


def repeated_patterns(questions, threshold: float = 0.6) -> dict:
    """رصد الأنماط المتكررة: نفس الفكرة بصياغات مختلفة (البند ٩٧٤)."""
    groups = []
    for q in questions or []:
        text = q.get("text") if isinstance(q, dict) else str(q)
        year = q.get("year") if isinstance(q, dict) else None
        key = set(_norm(text).split()) - DEMAND_SET
        if not key:
            continue
        for g in groups:
            inter = len(key & g["key"])
            union = len(key | g["key"]) or 1
            if inter / union >= threshold:
                g["items"].append({"text": text, "year": year})
                g["key"] |= key
                break
        else:
            groups.append({"key": key, "items": [{"text": text, "year": year}]})
    repeated = [g for g in groups if len(g["items"]) > 1]
    for g in repeated:
        forms = [i["text"] for i in g["items"]]
        g["note"] = f"الفكرة واحدة في {len(forms)} صيغة — المطلوب ثابت والشكل بيتغير"
        del g["key"]
    for g in groups:
        g.pop("key", None)
    return {"ok": True, "groups": len(groups), "repeated": repeated,
            "verdict": (f"{len(repeated)} فكرة متكررة في {len(groups)} مجموعة"
                        if repeated else "مفيش تكرار واضح في الصياغات")}


def balanced_mock(bank, branches, size: int = 10) -> dict:
    """نموذج استرشادي موازي لتوزيع فروع المادة (البند ٩٧٥)."""
    branches = [b for b in (branches or []) if str(b.get("name") or "").strip()]
    if not branches:
        return {"ok": False, "verdict": "مفيش فروع محددة — النموذج مش متوازن"}
    total_weight = sum(float(b.get("weight", 1)) for b in branches) or 1.0
    pool = {}
    for q in bank or []:
        pool.setdefault(q.get("branch", ""), []).append(q)
    picks, shortfall = [], []
    for b in branches:
        want = max(1, round(size * float(b.get("weight", 1)) / total_weight))
        avail = pool.get(b["name"], [])
        take = avail[:want]
        picks.extend({"branch": b["name"], "q": q} for q in take)
        if len(take) < want:
            shortfall.append({"branch": b["name"], "want": want, "have": len(take)})
    return {"ok": not shortfall, "size": len(picks), "picks": picks,
            "shortfall": shortfall,
            "verdict": (f"نموذج من {len(picks)} سؤال موزّع على {len(branches)} فرع"
                        if not shortfall else
                        "بنك الأسئلة مش كافي: " + "، ".join(
                            f"{s['branch']} ناقص {s['want'] - s['have']}" for s in shortfall))}


def question_mode(stem: str) -> dict:
    """تصنيف السؤال مباشر أم استنتاجي، وتوجيه زمن الحل (البند ٩٧٦)."""
    text = str(stem or "")
    inferential = re.search(r"(لماذا|علل|استنتج|استنبط|قارن|وازن|حلل|فسر|بمَ تعليل|ما وجه)", text)
    direct = re.search(r"(ما حكم|ما تعريف|اذكر|عدد|عرّف|عرف|اكتب|ما دليل)", text)
    if inferential and not direct:
        return {"mode": "استنتاجي", "advice": "اتمهل: حدّد القاعدة أو المقدمة قبل ما تكتب الإجابة",
                "verdict": "سؤال استنتاجي — مش بيتحل بالحفظ"}
    if direct and not inferential:
        return {"mode": "مباشر", "advice": "جاوب بالمقرر كما هو، وسيب التفصيل لو طُلب",
                "verdict": "سؤال مباشر — الحفظ المقرر كافي"}
    if inferential and direct:
        return {"mode": "مركب", "advice": "اقسم السؤال: جزء منقول من المقرر وجزء استنتاج",
                "verdict": "سؤال مركب من مباشر واستنتاجي"}
    return {"mode": "غير محدد", "advice": "اقرأ السؤال مرة تانية وحدّد المطلوب قبل الحل",
            "verdict": "مش واضح من الصياغة — محتاج قراءة أدق"}


def weakness_focus(error_log, bank, limit: int = 5) -> dict:
    """تجميع الأسئلة المتوقعة من نقاط الضعف السابقة (البند ٩٧٧)."""
    counts = {}
    for e in error_log or []:
        lesson = e.get("lesson") or ""
        if not lesson:
            continue
        counts[lesson] = counts.get(lesson, 0) + 1
    weak = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    if not weak:
        return {"ok": False, "verdict": "مفيش سجل أخطاء — مفيش نقاط ضعف محددة"}
    lessons = {w[0] for w in weak}
    questions = [q for q in (bank or []) if q.get("lesson") in lessons]
    return {"ok": bool(questions), "weak": [{"lesson": l, "errors": c} for l, c in weak],
            "questions": questions,
            "verdict": (f"نموذج مركّز على {len(lessons)} درس فيها أخطاء متكررة"
                        if questions else "الدروس الضعيفة مالهاش أسئلة في البنك")}


def compare_to_model(student_answer: str, model_elements) -> dict:
    """مقارنة الإجابة بنموذج الإجابة المعتمد عنصرًا بعنصر (البند ٩٧٨)."""
    answer = _norm(student_answer)
    rows = []
    for el in model_elements or []:
        text = el.get("text") if isinstance(el, dict) else str(el)
        marks = float(el.get("marks", 1)) if isinstance(el, dict) else 1.0
        keywords = el.get("keywords") if isinstance(el, dict) else None
        keys = [_norm(k) for k in (keywords or _norm(text).split()[:3]) if _norm(k)]
        present = bool(keys) and all(k in answer for k in keys)
        rows.append({"element": text, "marks": marks, "present": present})
    if not rows:
        return {"ok": False, "verdict": "مفيش نموذج إجابة معتمد للمقارنة"}
    got = sum(r["marks"] for r in rows if r["present"])
    total = sum(r["marks"] for r in rows) or 1.0
    missing = [r["element"] for r in rows if not r["present"]]
    return {"ok": not missing, "rows": rows, "score": round(got, 2), "total": total,
            "missing": missing,
            "verdict": (f"{got:g}/{total:g} من عناصر النموذج موجودة"
                        if not missing else
                        "ناقص من الإجابة: " + "، ".join(missing))}


def split_compound(stem: str) -> dict:
    """كشف الأسئلة المركبة وتفكيك مطالبها (البند ٩٨١)."""
    text = str(stem or "")
    parts = re.split(r"(?:^|[\s،.:؛])(?:و)?(?=" + "|".join(DEMAND_VERBS) + ")", text)
    demands = [p.strip(" ،.:؛") for p in parts if p.strip(" ،.:؛")]
    lettered = re.findall(r"(?:^|[\s(])([أ-ي])\)", text)
    count = max(len(demands), len(lettered))
    if count <= 1:
        return {"ok": True, "compound": False, "demands": demands or [text.strip()],
                "verdict": "سؤال بمطلب واحد"}
    return {"ok": True, "compound": True, "demands": demands,
            "rule": "كل مطلب في سطر مستقل — الإجابة عن جزء وتسيب جزء = درجة ناقصة",
            "verdict": f"سؤال مركب من {count} مطالب"}


def add_to_review_bank(wrong_items, existing=None, due_in_days: int = 3) -> dict:
    """بنك مراجعة من أسئلة النماذج الخاطئة مع إعادة طرح بعد أيام (البند ٩٨٢)."""
    bank = list(existing or [])
    known = {_norm(b.get("text", "")) for b in bank}
    added = 0
    for item in wrong_items or []:
        text = item.get("text") if isinstance(item, dict) else str(item)
        key = _norm(text)
        if not key or key in known:
            continue
        known.add(key)
        bank.append({"text": text, "due_in_days": due_in_days, "attempts": 0})
        added += 1
    return {"ok": bool(bank), "added": added, "bank": bank, "due_in_days": due_in_days,
            "verdict": (f"{added} سؤال جديد في بنك المراجعة، يتعاد بعد {due_in_days} أيام"
                        if added else "مفيش أسئلة جديدة تتضاف للمراجعة")}


def handle_unfamiliar(stem: str, known_rules) -> dict:
    """التعامل مع سؤال غير مألوف: تفكيكه إلى قاعدة معروفة (البند ٩٨٤)."""
    text = _norm(stem)
    rules = [r for r in (known_rules or []) if str(r).strip()]
    if not rules:
        return {"ok": False, "verdict": "مفيش قواعد مخزنة — مش هقدر أوصله بقاعدة معروفة"}
    hits = [r for r in rules if _norm(r) and any(w in text for w in _norm(r).split() if len(w) > 2)]
    if not hits:
        return {"ok": False, "rules": [],
                "verdict": "السؤال مالوش قاعدة مطابقة — يتعلّم كقاعدة جديدة مش يتخمّن"}
    return {"ok": True, "rules": hits[:3],
            "guide": "ابدأ بالقاعدة اللي تعرفها، وبعدين طبّقها على الحالة الجديدة",
            "verdict": f"السؤال بيرجع لـ{len(hits[:3])} قاعدة من المنهج"}


def accuracy_vs_speed(sessions) -> dict:
    """قياس الدقة مقابل سرعة الإنجاز (البند ٩٨٥)."""
    rows = [s for s in (sessions or []) if s.get("items")]
    if not rows:
        return {"ok": False, "verdict": "مفيش جلسات مسجلة"}
    out, slow = [], []
    for s in rows:
        items = int(s["items"])
        correct = int(s.get("correct", 0))
        seconds = float(s.get("seconds", 0))
        per_item = round(seconds / items, 1) if items else 0.0
        acc = round(100.0 * correct / items, 1) if items else 0.0
        out.append({"name": s.get("name", ""), "accuracy": acc, "sec_per_item": per_item})
        if per_item > 0 and s.get("limit_sec_per_item") and per_item > float(s["limit_sec_per_item"]):
            slow.append(s.get("name", ""))
    avg = round(sum(r["accuracy"] for r in out) / len(out), 1)
    return {"ok": True, "sessions": out, "avg_accuracy": avg, "over_time": slow,
            "verdict": (f"متوسط الدقة {avg}% — الوقت بيضيع في: "
                        + ("التردد بين الاختيارات" if slow else "مفيش تجاوز للوقت المحدد"))
                       }


def deep_understanding_split(bank) -> dict:
    """عزل الأسئلة التي تحتاج فهمًا لا حفظًا (البند ٩٨٦)."""
    deep, recall = [], []
    for q in bank or []:
        text = str(q.get("text", q) if isinstance(q, dict) else q)
        mode = question_mode(text)["mode"]
        (deep if mode in ("استنتاجي", "مركب") else recall).append(text)
    return {"ok": bool(deep), "deep": deep, "recall": recall,
            "guide": "اشرح الفكرة بكلماتك الأول، وبعدها اكتب الإجابة الدقيقة",
            "verdict": (f"{len(deep)} سؤال فهم وتطبيق مقابل {len(recall)} حفظ"
                        if deep else "البنك كله أسئلة حفظ — محتاج أسئلة تطبيق")}


def pivotal_words(stem: str) -> dict:
    """الكلمات المفصلية في صياغة السؤال وما تطلبه بدقة (البند ٩٨٧)."""
    text = str(stem or "")
    found = []
    for word, demand in PIVOTAL.items():
        if re.search(r"(?:^|[\s،.:؛])" + re.escape(word) + r"(?![\u0621-\u064a])", text):
            found.append({"word": word, "demand": demand})
    if not found:
        return {"ok": False, "found": [],
                "verdict": "مفيش كلمة مفصلية — السؤال عام، اقرأه مرة تانية"}
    return {"ok": True, "found": found,
            "drill": "حدّد الكلمة المفصلية قبل ما تبدأ تكتب",
            "verdict": "المطلوب بدقة: " + " / ".join(f["word"] for f in found)}


def error_breakdown(errors) -> dict:
    """تصنيف الأخطاء: نسيان / خلط / سوء قراءة (البند ٩٩٠)."""
    counts = {t: 0 for t in ERROR_TYPES}
    unknown = []
    for e in errors or []:
        kind = e.get("type") if isinstance(e, dict) else str(e)
        if kind in counts:
            counts[kind] += 1
        else:
            unknown.append(kind)
    total = sum(counts.values())
    if not total:
        return {"ok": False, "counts": counts, "unknown": unknown,
                "verdict": "مفيش أخطاء مصنفة"}
    top = max(counts.items(), key=lambda kv: kv[1])
    fix = {"نسيان معلومة": "مراجعة موزعة على أيام، مش ليلة الامتحان",
           "خلط بين متشابهين": "جدول فروق بين المتشابهين في عمودين",
           "خطأ قراءة السؤال": "علّم الكلمة المفصلية بالقلم قبل الحل"}[top[0]]
    return {"ok": True, "counts": counts, "total": total, "unknown": unknown,
            "top": top[0], "fix": fix,
            "verdict": f"أكبر سبب للأخطاء: {top[0]} ({top[1]} من {total}) — العلاج: {fix}"}


def stem_constraints(stem: str) -> dict:
    """استخراج القيود والمعطيات من نص السؤال نفسه (البند ٩٩٣)."""
    text = str(stem or "")
    found = []
    for m in CONSTRAINT_MARKERS:
        if re.search(r"(?:^|[\s،.:؛])" + re.escape(m) + r"(?![\u0621-\u064a])", text):
            found.append(m)
    if not found:
        return {"ok": False, "constraints": [],
                "verdict": "السؤال مفيهوش قيد صريح — مفيش معطى يتوظف"}
    return {"ok": True, "constraints": found,
            "rule": "كل قيد في السؤال لازم يظهر في الإجابة، وإلا الإجابة ناقصة",
            "verdict": "القيود اللي في السؤال: " + "، ".join(found)}
