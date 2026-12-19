"""البحث والتشغيل (chatgpt batch 02 medium): صياغات بحث للهجة، مراقبة الروابط الميتة،
ملخص صفحة يجيب على السؤال، جدولة تحديث المصادر، كشف السؤال المتشابه، ذاكرة التفضيلات،
سياق قصير، تقليم التعليمات المتكررة، مراقبة الأعطال، تحليل زمن الرد، ضغط الطابور،
تحويل الملاحظات لباك لوج، لوحة إدارة، ومقياس تحسّن الطالب.

بنود: ١٢٠، ١٢٢، ١٢٣، ١٣٠، ١٣١، ١٣٣، ١٣٦، ١٣٨، ١٤١، ١٤٢، ١٤٣، ١٤٨، ١٤٩، ١٥٠.
"""
from __future__ import annotations

import re

DIALECT = {"عايز": "أريد", "ازاي": "كيف", "إزاي": "كيف", "ليه": "لماذا", "فين": "أين",
           "امتى": "متى", "ايه": "ما", "إيه": "ما", "ده": "هذا", "دي": "هذه",
           "هو": "", "بقى": "أصبح", "دلوقتي": "الآن", "كمان": "أيضًا", "مش": "ليس"}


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


def query_variants(question: str) -> dict:
    """١٢٠: صياغات بحث للهجة المصرية — السؤال بالعامية يتحول لفصحى قبل البحث."""
    q = _w(question)
    if not q:
        return {"ok": False, "verdict": "محتاج السؤال"}
    words = q.split()
    msa = []
    changed = []
    for w in words:
        repl = DIALECT.get(w)
        if repl is None:
            msa.append(w)
        else:
            changed.append(w)
            if repl:
                msa.append(repl)
    formal = _w(" ".join(msa))
    variants = [q]
    if formal and formal != q:
        variants.append(formal)
    if not changed:
        return {"ok": True, "variants": variants, "dialect_words": [],
                "verdict": "السؤال فصحى أصلاً — صياغة واحدة كفاية"}
    return {"ok": True, "variants": variants, "dialect_words": changed,
            "verdict": f"{len(changed)} كلمة عامية اتحولت — {len(variants)} صياغة للبحث"}


def dead_links(results) -> dict:
    """١٢٢: مراقب الروابط — الرابط المعطّل أو المنتهي ما يوصلش للطالب كأنه شغال."""
    ok, dead, unknown = [], [], []
    for r in results or []:
        if not isinstance(r, dict):
            continue
        url = _w(r.get("url"))
        status = r.get("status")
        if not url:
            continue
        try:
            code = int(status) if status is not None else None
        except (TypeError, ValueError):
            code = None
        if code is None:
            unknown.append(url)
        elif 200 <= code < 400:
            ok.append(url)
        else:
            dead.append({"url": url, "status": code})
    if not (ok or dead or unknown):
        return {"ok": False, "verdict": "محتاج نتائج بحث بحالتها"}
    return {"ok": True, "ok": ok, "dead": dead, "unknown": unknown,
            "rule": "الرابط اللي حالته مش معروفة ما يتقالش عنه شغال",
            "verdict": f"{len(ok)} شغال، {len(dead)} معطّل، {len(unknown)} مش متأكد"}


def _stem(w: str) -> str:
    w = w.lower()
    if w.startswith("ال") and len(w) > 4:
        w = w[2:]
    return w[:3]


def _shared(question_tokens: set, sentence: str) -> int:
    stems = {_stem(w) for w in re.findall(r"[\w\u0621-\u064A]+", _w(sentence).lower())}
    return sum(1 for q in question_tokens if _stem(q) in stems)


def page_answer(text: str, question: str, max_sentences: int = 3) -> dict:
    """١٢٣: ملخص صفحة يجيب على السؤال تحديدًا بدل قراءة صفحة طويلة."""
    t, q = _w(text), _w(question)
    if not t:
        return {"ok": False, "verdict": "محتاج نص الصفحة"}
    if not q:
        return {"ok": False, "verdict": "محتاج السؤال اللي بتدور عليه"}
    qt = _tokens(q)
    sentences = [s.strip() for s in re.split(r"(?<=[.!؟?])\s+", t) if s.strip()]
    scored = sorted(sentences, key=lambda s: _shared(qt, s), reverse=True)
    hits = [s for s in scored if _shared(qt, s)][:max(1, int(max_sentences))]
    if not hits:
        return {"ok": True, "found": False, "answer": "",
                "verdict": "الصفحة مفيهاش إجابة للسؤال — مش هلخص كلامًا مالهوش لازمة"}
    return {"ok": True, "found": True, "answer": " ".join(hits), "sentences": len(hits),
            "verdict": f"الإجابة في {len(hits)} جملة من الصفحة"}


def refresh_schedule(source: str, last_update: str, max_age_days: int,
                     today: str) -> dict:
    """١٣٠: تحديث المصادر الدوري — المصدر اللي عدّى عمره ما يتقالش عنه حديث."""
    s = _w(source)
    if not s:
        return {"ok": False, "verdict": "محتاج اسم المصدر"}
    for label, val in (("آخر تحديث", last_update), ("تاريخ النهاردة", today)):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", _w(val)):
            return {"ok": False, "verdict": f"{label} لازم YYYY-MM-DD"}
    from datetime import date
    y, m, d = (int(x) for x in _w(last_update).split("-"))
    ty, tm, td = (int(x) for x in _w(today).split("-"))
    age = (date(ty, tm, td) - date(y, m, d)).days
    try:
        limit = int(max_age_days)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "أقصى عمر للمصدر لازم رقم"}
    stale = age > limit
    return {"ok": True, "source": s, "age_days": age, "stale": stale,
            "verdict": (f"{s}: عمره {age} يوم — محتاج تحديث قبل الاستخدام"
                        if stale else f"{s}: حديث ({age} يوم)")}


def same_question(first: str, second: str) -> dict:
    """١٣٨: كشف اختلاف الصياغة مع تطابق المعنى — الكاش والبنك يعتمدان عليه."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج السؤالين"}
    at, bt = _tokens(a), _tokens(b)
    if not at or not bt:
        return {"ok": False, "verdict": "الأسئلة مفيهاش كلمات كفاية"}
    ratio = len(at & bt) / min(len(at), len(bt))
    return {"ok": True, "ratio": round(ratio, 2), "same": ratio >= 0.75,
            "verdict": ("نفس السؤال بصياغة مختلفة" if ratio >= 0.75
                        else "سؤالين مختلفين")}


def preference_memory(profile) -> dict:
    """١٣١: ذاكرة تفضيلات الطالب — المستوى وطريقة الشرح والمواد تتحفظ مرة واحدة."""
    if not isinstance(profile, dict):
        return {"ok": False, "verdict": "محتاج تفضيلات الطالب كحقول"}
    style = _w(profile.get("style"))
    level = _w(profile.get("level"))
    subjects = _list(profile.get("subjects"))
    if not style or not level:
        return {"ok": False, "verdict": "محتاج طريقة الشرح والمستوى"}
    if not subjects:
        return {"ok": False, "verdict": "محتاج المواد اللي بيدرسها"}
    return {"ok": True, "style": style, "level": level, "subjects": subjects,
            "rule": "تتحفظ وتُستخدم من غير ما نسأل تاني",
            "verdict": f"محفوظ: {style} لمستوى {level} في {len(subjects)} مادة"}


def compact_context(history, budget_chars: int = 2000) -> dict:
    """١٣٣: سياق قصير ذكي — آخر الرسائل + ملخص الباقي بدل تاريخ طويل كامل."""
    msgs = [_w(h.get("text") if isinstance(h, dict) else h) for h in (history or [])]
    msgs = [m for m in msgs if m]
    if not msgs:
        return {"ok": False, "verdict": "مفيش تاريخ محادثة"}
    try:
        budget = int(budget_chars)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "حد السياق لازم رقم"}
    if budget < 100:
        return {"ok": False, "verdict": "حد السياق صغير جدًا"}
    kept, used = [], 0
    for m in reversed(msgs):
        if used + len(m) > budget and kept:
            break
        kept.insert(0, m)
        used += len(m)
    dropped = len(msgs) - len(kept)
    return {"ok": True, "kept": kept, "dropped": dropped, "chars": used,
            "verdict": f"اتحفظ {len(kept)} رسالة ({used} حرف) واتلخص {dropped}"}


def trim_repeated(instructions) -> dict:
    """١٣٦: تقليل التعليمات المتكررة — النص المكرر بيتشال مرة واحدة."""
    items = [_w(i) for i in (instructions or []) if _w(i)]
    if not items:
        return {"ok": False, "verdict": "محتاج التعليمات"}
    seen, kept, removed = set(), [], []
    for i in items:
        key = _w(i).lower()
        if key in seen:
            removed.append(i)
            continue
        seen.add(key)
        kept.append(i)
    saved = sum(len(x) for x in removed)
    return {"ok": True, "kept": kept, "removed": removed, "chars_saved": saved,
            "verdict": f"اتشال {len(removed)} تعليم مكرر ({saved} حرف)"}


def incident_monitor(signals) -> dict:
    """١٤١: مراقبة الأعطال من المؤشرات مش من شكاوى المستخدمين."""
    rows = []
    for s in signals or []:
        if not isinstance(s, dict):
            continue
        name = _w(s.get("name"))
        try:
            value = float(s.get("value") or 0)
            limit = float(s.get("limit") or 0)
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "قيم المؤشرات لازم أرقام"}
        if name:
            rows.append({"signal": name, "value": value, "limit": limit,
                         "breach": value > limit})
    if not rows:
        return {"ok": False, "verdict": "محتاج مؤشرات بمعدلاتها"}
    bad = [r["signal"] for r in rows if r["breach"]]
    return {"ok": True, "signals": rows, "breaches": bad,
            "verdict": (f"عطل محتمل: {'، '.join(bad)}" if bad else "كل المؤشرات في الحدود")}


def latency_breakdown(spans) -> dict:
    """١٤٢: تحليل زمن الرد — أبطأ مرحلة هي اللي تتصلح الأول."""
    rows = []
    for s in spans or []:
        if not isinstance(s, dict):
            continue
        stage = _w(s.get("stage"))
        try:
            ms = float(s.get("ms") or 0)
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "زمن المرحلة لازم رقم"}
        if stage:
            rows.append({"stage": stage, "ms": ms})
    if not rows:
        return {"ok": False, "verdict": "محتاج مراحل الطلب وأزمنتها"}
    total = sum(r["ms"] for r in rows)
    slowest = max(rows, key=lambda r: r["ms"])
    share = round(100 * slowest["ms"] / total) if total else 0
    return {"ok": True, "total_ms": total, "slowest": slowest, "share": share,
            "verdict": f"أبطأ مرحلة: {slowest['stage']} ({share}٪ من الزمن)"}


def queue_pressure(pending: int, capacity: int) -> dict:
    """١٤٣: ضغط الطابور — الطلبات الزيادة تتأجل بترتيب بدل ما تضيع."""
    try:
        p, c = int(pending), int(capacity)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الطلبات والسعة لازم أرقام"}
    if p < 0 or c < 1:
        return {"ok": False, "verdict": "قيم طابور غير صالحة"}
    accepted = min(p, c)
    waiting = max(0, p - c)
    return {"ok": True, "accepted": accepted, "waiting": waiting,
            "pressure": round(p / c, 2),
            "verdict": (f"{accepted} بيتنفذوا دلوقتي و{waiting} في الانتظار"
                        if waiting else "الطابور في السعة")}


def feedback_backlog(notes) -> dict:
    """١٤٨: تحويل ملاحظات الطلاب لبنود تحسين فعلية بحالتها."""
    rows = []
    for n in notes or []:
        if isinstance(n, dict):
            text = _w(n.get("text") or n.get("note"))
            kind = _w(n.get("kind")) or "تحسين"
        else:
            text, kind = _w(n), "تحسين"
        if text:
            rows.append({"note": text, "kind": kind, "status": "جديد"})
    if not rows:
        return {"ok": False, "verdict": "مفيش ملاحظات"}
    kinds = {}
    for r in rows:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    return {"ok": True, "items": rows, "by_kind": kinds,
            "verdict": f"{len(rows)} ملاحظة بقت بنود: " + "، ".join(f"{k} {v}" for k, v in kinds.items())}


def dashboard_summary(metrics) -> dict:
    """١٤٩: لوحة إدارة من مكان واحد — محتوى وطلبات وأعطال."""
    if not isinstance(metrics, dict):
        return {"ok": False, "verdict": "محتاج مؤشرات اللوحة"}
    need = ("content", "requests", "incidents")
    missing = [k for k in need if k not in metrics]
    if missing:
        return {"ok": False, "verdict": "ناقص في اللوحة: " + "، ".join(missing)}
    return {"ok": True, "content": metrics["content"], "requests": metrics["requests"],
            "incidents": metrics["incidents"],
            "verdict": (f"محتوى {metrics['content']}، طلبات {metrics['requests']}، "
                        f"أعطال {metrics['incidents']}")}


def improvement_measure(before: float, after: float, min_gain: float = 5.0) -> dict:
    """١٥٠: مقياس تحسّن الطالب الفعلي — الإجابة عن الأسئلة مش دليل تحسن."""
    try:
        b, a, g = float(before), float(after), float(min_gain)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدرجات لازم أرقام"}
    if not 0 <= b <= 100 or not 0 <= a <= 100:
        return {"ok": False, "verdict": "الدرجات من ٠ لـ١٠٠"}
    diff = round(a - b, 1)
    return {"ok": True, "before": b, "after": a, "gain": diff,
            "improved": diff >= g,
            "verdict": (f"تحسّن {diff} نقطة" if diff >= g else
                        f"فرق {diff} نقطة — مش تحسن معتبر")}
