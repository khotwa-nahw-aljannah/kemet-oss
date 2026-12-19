"""سجل الادعاءات والبنك المحلي (gemini batch 06 medium): نوع الإسناد لكل ادعاء، الادعاء
المكرر بلا إثبات، الادعاءات المتقابلة، قوة الإسناد في البنك، أرشيف المتراجَع، البنك قبل
المزوّد الخارجي، تنظيف التكرارات، الأسئلة اليتيمة، الصيانة الجزئية، تمييز المتن عن الحاشية،
تناسق الضبط، بطاقة الاستثناءات، أثر التعديل على الذاكرة، سلامة القيود تحت التزامن،
تعارض الذاكرة الطويلة مع السؤال، واستقرار البيلد.

بنود: ٥٩٤، ٥٩٥، ٥٩٦، ٥٩٧، ٥٩٨، ٦٠٠، ٦٠١، ٦٠٢، ٦٠٣، ٦٠٤، ٦٠٦، ٦٠٨، ٦٠٩، ٦١٠،
٦١٢، ٦١٣.
"""
from __future__ import annotations

import re

ISNAD = {"نص صريح": 3, "قاعدة": 2, "استنتاج": 1}

LAYERS = {"متن": "النص المقرر المعتمد", "شرح": "توضيح من الشارح",
          "حاشية": "تعليق على الشرح"}


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def _tokens(text) -> set:
    return {w for w in re.sub(r"[^\w\u0621-\u064A]+", " ", _w(text).lower()).split() if len(w) > 2}


def claim_record(claim: str, evidence_type: str, reference: str = "") -> dict:
    """٥٩٤: ربط الادعاء بنوع إسناده ومرجعه، والنص الصريح مش زي الاستنتاج."""
    c = _w(claim)
    et = _w(evidence_type)
    if not c:
        return {"ok": False, "verdict": "محتاج نص الادعاء"}
    if et not in ISNAD:
        return {"ok": False, "verdict": "نوع الإسناد لازم: " + "، ".join(ISNAD)}
    ref = _w(reference)
    if et == "نص صريح" and not ref:
        return {"ok": False, "verdict": "«نص صريح» بلا مرجع نص مش مقبول"}
    return {"ok": True, "claim": c, "evidence_type": et, "reference": ref,
            "strength": ISNAD[et],
            "verdict": f"{et} (قوة {ISNAD[et]}/3)" + (f" — {ref}" if ref else "")}


def duplicate_unsupported(claim: str, existing) -> dict:
    """٥٩٥: كشف الادعاء المكرر بلا سند في السجل أو البنك."""
    c = _w(claim)
    if not c:
        return {"ok": False, "verdict": "محتاج الادعاء"}
    ct = _tokens(c)
    for e in existing or []:
        if not isinstance(e, dict):
            continue
        other = _w(e.get("claim") or e.get("text"))
        if not other:
            continue
        ot = _tokens(other)
        if not ot:
            continue
        if len(ct & ot) / min(len(ct), len(ot)) >= 0.7:
            return {"ok": True, "duplicate": True, "existing": other,
                    "has_source": bool(_w(e.get("reference")) or _w(e.get("evidence_type"))),
                    "verdict": ("ادعاء مكرر وبلا سند — يتوقف لحد ما يتسند"
                                if not (_w(e.get("reference")) or _w(e.get("evidence_type")))
                                else "ادعاء مكرر لكن مسنود")}
    return {"ok": True, "duplicate": False, "verdict": "مفيش ادعاء مكرر"}


def opposing_claims(first, second) -> dict:
    """٥٩٦: الادعاءان المتعارضان جانبًا بجانب مع السياق والقيد اللي يضبط كل واحد."""
    a, b = first or {}, second or {}
    if not isinstance(a, dict) or not isinstance(b, dict):
        return {"ok": False, "verdict": "الادعاءان لازم يكونوا حقولًا"}
    ca, cb = _w(a.get("claim")), _w(b.get("claim"))
    if not ca or not cb:
        return {"ok": False, "verdict": "محتاج نص الادعاءين"}
    sa, sb = _w(a.get("context") or a.get("qayd")), _w(b.get("context") or b.get("qayd"))
    if not sa or not sb:
        return {"ok": False, "verdict": "محتاج سياق أو قيد كل ادعاء — بلا سياق التعارض وهمي"}
    return {"ok": True, "first": {"claim": ca, "context": sa},
            "second": {"claim": cb, "context": sb},
            "verdict": f"الفرق سياقي: «{sa}» مقابل «{sb}»"}


def isnad_strength(question) -> dict:
    """٥٩٧: درجة ثقة مرجعية لسؤال البنك حسب اكتمال حقوله."""
    if not isinstance(question, dict):
        return {"ok": False, "verdict": "محتاج سؤال البنك كحقول"}
    fields = {"source": 2, "explanation": 1, "distractors": 1}
    got, missing = 0, []
    for f, weight in fields.items():
        if _w(question.get(f)):
            got += weight
        else:
            missing.append(f)
    total = sum(fields.values())
    return {"ok": True, "score": round(got / total, 2), "missing": missing,
            "verdict": (f"ثقة مرجعية {got}/{total}" +
                        (f" — ناقص: {'، '.join(missing)}" if missing else " — مكتمل"))}


def retract_claim(claim: str, reason: str, date: str, history=None) -> dict:
    """٥٩٨: أرشفة الادعاء المتراجَع بسببه وتاريخه بدل الحذف النهائي."""
    c, r = _w(claim), _w(reason)
    if not c or not r:
        return {"ok": False, "verdict": "محتاج الادعاء وسبب التراجع"}
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", _w(date)):
        return {"ok": False, "verdict": "تاريخ التراجع لازم YYYY-MM-DD"}
    archive = list(history or []) + [{"claim": c, "reason": r, "date": _w(date)}]
    return {"ok": True, "archive": archive, "count": len(archive),
            "rule": "الادعاء المتراجَع يتأرشف — مفيش حذف يخفي أصل الخطأ",
            "verdict": f"اتأرشف: {c} ({r})"}


def bank_first(question: str, bank) -> dict:
    """٦٠٠: البنك المحلي قبل أي مزوّد خارجي — الإجابة الموثقة أولًا."""
    q = _w(question)
    if not q:
        return {"ok": False, "verdict": "محتاج السؤال"}
    qt = _tokens(q)
    for item in bank or []:
        if not isinstance(item, dict):
            continue
        text = _w(item.get("question") or item.get("text"))
        answer = _w(item.get("answer"))
        if not text or not answer:
            continue
        it = _tokens(text)
        if it and len(qt & it) / min(len(qt), len(it)) >= 0.75:
            approved = bool(item.get("approved", True))
            return {"ok": True, "hit": True, "answer": answer, "approved": approved,
                    "verdict": ("إجابة محلية موثقة — مفيش داعي للمزوّد الخارجي" if approved
                                else "مطابقة لكن غير معتمدة — مش تترجع كإجابة نهائية")}
    return {"ok": True, "hit": False, "verdict": "مفيش مطابقة في البنك — يروح للمزوّد"}


def dedupe_bank(items) -> dict:
    """٦٠١: تنظيف تكرارات البنك المحلي، والفروق الدقيقة تفضل موثقة."""
    kept, dups = [], []
    for it in items or []:
        text = _w(it.get("question") if isinstance(it, dict) else it)
        if not text:
            continue
        tt = _tokens(text)
        for k in kept:
            kt = _tokens(k)
            if kt and tt and len(tt & kt) / min(len(tt), len(kt)) >= 0.85:
                dups.append({"kept": k, "duplicate": text})
                break
        else:
            kept.append(text)
    if not kept:
        return {"ok": False, "verdict": "محتاج أسئلة البنك"}
    return {"ok": True, "kept": kept, "duplicates": dups,
            "rule": "الدمج للنسخ المتطابقة، والفروق الدقيقة تتوثق مش تتشال",
            "verdict": f"{len(kept)} سؤال بعد التنظيف، و{len(dups)} مكرر"}


def orphan_questions(items, required=("answer", "reference")) -> dict:
    """٦٠٢: الأسئلة اليتيمة الناقصة حقول إلزامية، بتوسم لحد ما تكتمل."""
    req = _list(required)
    if not req:
        return {"ok": False, "verdict": "محتاج الحقول الإلزامية"}
    orphans = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        missing = [f for f in req if not _w(it.get(f))]
        if missing:
            orphans.append({"question": _w(it.get("question") or it.get("text")),
                            "missing": missing})
    return {"ok": True, "orphans": orphans,
            "verdict": (f"{len(orphans)} سؤال ناقص حقول" if orphans
                        else "كل الأسئلة مكتملة الحقول")}


def partial_maintenance(section: str, active_sections) -> dict:
    """٦٠٣: صيانة جزئية — القسم قيد التحديث بس، والباقي شغال."""
    s = _w(section)
    active = _list(active_sections)
    if not s:
        return {"ok": False, "verdict": "محتاج القسم اللي عليه صيانة"}
    if not active:
        return {"ok": False, "verdict": "محتاج أقسام البنك النشطة"}
    if s not in active:
        return {"ok": False, "verdict": f"{s} مش من الأقسام النشطة"}
    reading = [x for x in active if x != s]
    return {"ok": True, "maintenance": [s], "reading": reading,
            "verdict": f"صيانة على {s}، والقراءة شغالة على {len(reading)} قسم"}


def text_layer(source_type: str, text: str = "") -> dict:
    """٦٠٤: تمييز المتن المقرر عن الشرح والحاشية، وكل عبارة بتتقال بأصلها."""
    st = _w(source_type)
    if st not in LAYERS:
        return {"ok": False, "verdict": "نوع المصدر لازم: " + "، ".join(LAYERS)}
    t = _w(text)
    return {"ok": True, "layer": st, "meaning": LAYERS[st], "text": t,
            "label": f"[{st}]",
            "verdict": f"{LAYERS[st]}" + (f": {t}" if t else "")}


def diacritic_consistency(sentences) -> dict:
    """٦٠٦: تناسق الضبط في آخر الكلمات — الاضطراب بعد التعديل بيتكشف قبل الإرسال."""
    ss = _list(sentences)
    if not ss:
        return {"ok": False, "verdict": "محتاج الجمل اللي هتفحصها"}
    bad = []
    for i, s in enumerate(ss, 1):
        words = [w for w in s.split() if re.search(r"[\u064B-\u0652]", w)]
        if len(words) >= 2:
            endings = {w[-1] for w in words}
            if len(endings) > 2:
                bad.append({"sentence": i, "endings": sorted(endings)})
    return {"ok": True, "inconsistent": bad,
            "verdict": (f"{len(bad)} جملة فيها اضطراب ضبط" if bad else "الضبط متسق")}


def exceptions_card(rule: str, exceptions) -> dict:
    """٦٠٨: بطاقة استثناءات مركزة مرتبطة بالقاعدة الأم."""
    r = _w(rule)
    ex = _list(exceptions)
    if not r:
        return {"ok": False, "verdict": "محتاج القاعدة الأم"}
    if not ex:
        return {"ok": True, "rule": r, "exceptions": [], "card": None,
                "verdict": f"{r}: مفيش استثناءات مسجلة"}
    return {"ok": True, "rule": r, "exceptions": ex,
            "card": f"{r} — يستثنى منها: " + "، ".join(ex),
            "verdict": f"{len(ex)} استثناء في بطاقة واحدة"}


def memory_update_scenarios(old_logic: str, new_logic: str, memory_cases) -> dict:
    """٦٠٩: أثر تعديل منطق الرد على الذاكرة الطويلة قبل النشر."""
    o, n = _w(old_logic), _w(new_logic)
    cases = _list(memory_cases)
    if not o or not n:
        return {"ok": False, "verdict": "محتاج المنطق القديم والجديد"}
    if o == n:
        return {"ok": False, "verdict": "المنطقين متطابقين — مفيش تعديل يتاختبر"}
    if not cases:
        return {"ok": False, "verdict": "محتاج حالات ذاكرة طويلة يشتغل عليها الاختبار"}
    return {"ok": True, "scenarios": [{"memory_case": c, "run_with": n} for c in cases],
            "verdict": f"{len(cases)} سيناريو على الذاكرة الطويلة"}


def constraint_consistency(reports) -> dict:
    """٦١٠: سلامة القيود والفهارس تحت ضغط قراءة وكتابة متزامنة."""
    rows = []
    for r in reports or []:
        if not isinstance(r, dict):
            continue
        rows.append({"check": _w(r.get("check")),
                     "violations": int(r.get("violations") or 0),
                     "lock_wait_ms": int(r.get("lock_wait_ms") or 0)})
    if not rows:
        return {"ok": False, "verdict": "محتاج تقارير فحص القيود"}
    bad = [r for r in rows if r["violations"] > 0]
    slow = [r for r in rows if r["lock_wait_ms"] > 500]
    return {"ok": True, "rows": rows, "violations": bad, "slow_locks": slow,
            "verdict": (f"{len(bad)} مخالفة قيود، و{len(slow)} استعلام بطيء"
                        if bad or slow else "القيود سليمة والأقفال مقبولة")}


def memory_conflict(question_facts, memory_facts) -> dict:
    """٦١٢: تعارض الذاكرة الطويلة مع معطى صريح في السؤال الحالي."""
    q = _list(question_facts)
    m = _list(memory_facts)
    if not q:
        return {"ok": False, "verdict": "محتاج معطيات السؤال الحالي"}
    if not m:
        return {"ok": True, "conflict": [], "verdict": "مفيش ذاكرة قديمة تتعارض"}
    def _key(f: str) -> str:
        return " ".join(_w(f).split()[:2])

    clashes = [x for x in q if any(_key(x) == _key(y) and x != y for y in m)]
    return {"ok": True, "conflict": clashes, "winner": "السؤال الحالي",
            "rule": "معطى السؤال الحالي يغلب الذاكرة، والتباين يتوضح للطالب",
            "verdict": (f"{len(clashes)} تعارض — الأولوية للسؤال الحالي" if clashes
                        else "مفيش تعارض بين السؤال والذاكرة")}


def build_stability(records) -> dict:
    """٦١٣: استقرار البيلد — الزمن والنتيجة لكل بيلد مقارنة باللي قبله."""
    rows = []
    for r in records or []:
        if not isinstance(r, dict):
            continue
        try:
            rows.append({"build": _w(r.get("build")),
                         "seconds": float(r.get("seconds") or 0),
                         "passed": bool(r.get("passed", True))})
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "زمن البيلد لازم رقم"}
    if not rows:
        return {"ok": False, "verdict": "محتاج سجل بيلدات"}
    cur, prev = rows[-1], (rows[-2] if len(rows) > 1 else None)
    slower = bool(prev and cur["seconds"] > prev["seconds"] * 1.2)
    return {"ok": True, "current": cur, "previous": prev, "slower": slower,
            "verdict": (f"{cur['build']}: أبطأ من اللي قبله بـ٢٠٪+" if slower
                        else f"{cur['build']}: الاستقرار مقبول")}
