"""سلامة المعرفة المشتركة وإصداراتها: مراجع المحتوى المشترك، حارس تلوث بنك المعرفة،
إصدارات المعرفة، هوية المؤسسة التعليمية، اختلاف النظم التعليمية، مصفوفة الإصدارات
(المنهج والطبعة)، وفاصل السنوات الدراسية.

بنود دفعة ١٠ chatgpt (high): ١٢٢٣–١٢٣٠.
"""
from __future__ import annotations

import hashlib
import re

PII_PATTERNS = {
    "رقم هاتف": r"(?:\+?\d[\d\s-]{7,}\d)",
    "بريد": r"[\w.+-]+@[\w-]+\.[\w.]+",
    "رقم جلوس": r"(?:رقم الجلوس|جلوس)\D{0,4}\d{2,}",
}

INSTITUTION_KEYS = ("institution_id", "system", "curriculum", "grade")

KNOWN_SYSTEMS = ("أزهر", "عام", "لغات", "فني", "دولي")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def shared_content_review(summary: str, owner_id: str = "") -> dict:
    """مراجع سلامة المحتوى المشترك: منع تسرب بيانات شخصية (البند ١٢٢٣)."""
    body = str(summary or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش محتوى للمراجعة"}
    hits = []
    for label, pattern in PII_PATTERNS.items():
        for m in re.finditer(pattern, body):
            hits.append({"kind": label, "match": m.group(0)[:20]})
    if owner_id and _norm(owner_id) and _norm(owner_id) in _norm(body):
        hits.append({"kind": "اسم/معرف صاحب الملخص", "match": str(owner_id)})
    if hits:
        return {"ok": False, "blocked": True, "hits": hits,
                "verdict": "ممنوع النشر: المحتوى فيه بيانات شخصية (" +
                           "، ".join(sorted({h["kind"] for h in hits})) + ")"}
    return {"ok": True, "hits": [], "verdict": "المحتوى المشترك نضيف من البيانات الشخصية"}


def knowledge_pollution_guard(entry: dict, sources) -> dict:
    """حارس تلوث بنك المعرفة: منع إدخال إجابة خاصة أو غير موثقة (البند ١٢٢٤)."""
    if not entry:
        return {"ok": False, "verdict": "مفيش بند للفحص"}
    body = str(entry.get("text") or "").strip()
    if not body:
        return {"ok": False, "verdict": "البند فاضي"}
    if entry.get("personal"):
        return {"ok": False, "blocked": True, "reason": "إجابة خاصة بطالب",
                "verdict": "مرفوض: الإجابة الخاصة ما تدخلش المعرفة العامة"}
    src = str(entry.get("source") or "").strip()
    if not src:
        return {"ok": False, "blocked": True, "reason": "مفيش مصدر",
                "verdict": "مرفوض: بند بلا مصدر — مفيش معرفة من غير توثيق"}
    known = {_norm(s) for s in (sources or [])}
    if known and _norm(src) not in known:
        return {"ok": False, "blocked": True, "reason": f"مصدر غير معتمد: {src}",
                "verdict": "مرفوض: المصدر مش في قائمة المصادر المعتمدة"}
    return {"ok": True, "source": src, "verdict": f"البند مقبول — مصدره {src}"}


def _digest(text: str) -> str:
    return hashlib.sha256(_norm(text).encode("utf-8")).hexdigest()[:10]


def publish_version(entries, previous=None) -> dict:
    """إصدار المعرفة المشتركة مع بصمة النسخة (البند ١٢٢٥)."""
    rows = list(entries or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش بنود تنشر"}
    version = (int((previous or {}).get("version", 0)) + 1)
    digest = _digest("|".join(sorted(_norm(e.get("text", "")) for e in rows)))
    return {"ok": True, "version": version, "digest": digest, "count": len(rows),
            "verdict": f"الإصدار {version} ({digest}) — {len(rows)} بند"}


def stamp_answer(answer: dict, version: dict) -> dict:
    """وسم إجابة الطالب بنسخة المعرفة المستخدمة (البند ١٢٢٥)."""
    if not version or version.get("version") is None or not version.get("digest"):
        return {"ok": False, "verdict": "مفيش نسخة معروفة — الإجابة مش موثقة"}
    out = dict(answer or {})
    out["knowledge_version"] = version["version"]
    out["knowledge_digest"] = version["digest"]
    return {"ok": True, "answer": out,
            "verdict": f"الإجابة موسومة بنسخة المعرفة {version['version']}"}


def institution_scope(student: dict, request: dict) -> dict:
    """هوية المؤسسة التعليمية: منع اختلاط إعدادات مؤسستين (البند ١٢٢٦)."""
    s_inst = str((student or {}).get("institution_id") or "").strip()
    r_inst = str((request or {}).get("institution_id") or "").strip()
    if not s_inst:
        return {"ok": False, "verdict": "الطالب مش مربوط بمؤسسة"}
    if not r_inst:
        return {"ok": True, "scope": s_inst,
                "verdict": f"الطلب بيستخدم إعدادات مؤسسة الطالب: {s_inst}"}
    if _norm(s_inst) != _norm(r_inst):
        return {"ok": False, "scope": None,
                "verdict": f"الطلب من مؤسسة {r_inst} والطالب في {s_inst} — مرفوض"}
    return {"ok": True, "scope": s_inst, "verdict": f"المؤسسة متطابقة: {s_inst}"}


def education_system_fit(student: dict, settings: dict) -> dict:
    """كشف اختلاف النظم التعليمية قبل تطبيق إعدادات (البند ١٢٢٧)."""
    system = str((student or {}).get("system") or "").strip()
    target = str((settings or {}).get("system") or "").strip()
    if not system:
        return {"ok": False, "verdict": "نظام الطالب غير محدد"}
    if not target:
        return {"ok": False, "verdict": "الإعدادات مش محددة لنظام معين"}
    if system not in KNOWN_SYSTEMS or target not in KNOWN_SYSTEMS:
        return {"ok": False, "verdict": "نظام تعليمي غير معروف"}
    if _norm(system) != _norm(target):
        return {"ok": False, "blocked": True,
                "verdict": f"إعدادات {target} مش مناسبة لطالب {system} — مرفوض"}
    return {"ok": True, "system": system, "verdict": f"الإعدادات مناسبة لنظام {system}"}


def curriculum_matrix(student: dict, available) -> dict:
    """مصفوفة الإصدارات: مطابقة المنهج والطبعة (البند ١٢٢٨)."""
    want = (str((student or {}).get("curriculum") or "").strip(),
            str((student or {}).get("edition") or "").strip())
    if not want[0]:
        return {"ok": False, "verdict": "منهج الطالب غير محدد"}
    rows = list(available or [])
    exact = [r for r in rows if _norm(r.get("curriculum", "")) == _norm(want[0])
             and _norm(r.get("edition", "")) == _norm(want[1])]
    if exact:
        return {"ok": True, "match": exact[0], "exact": True,
                "verdict": f"نسخة مطابقة: {want[0]} — طبعة {want[1]}"}
    same_curriculum = [r for r in rows if _norm(r.get("curriculum", "")) == _norm(want[0])]
    if same_curriculum:
        return {"ok": False, "exact": False, "near": same_curriculum,
                "verdict": f"المنهج موجود بس الطبعة مختلفة — محتاج تأكيد الطبعة"}
    return {"ok": False, "exact": False, "near": [],
            "verdict": f"مفيش نسخة مخزنة لمنهج {want[0]}"}


def academic_year_scope(record: dict, requested_year: str) -> dict:
    """فاصل السنوات الدراسية: منع خلط نتائج أعوام مختلفة (البند ١٢٣٠)."""
    year = str((record or {}).get("academic_year") or "").strip()
    if not year:
        return {"ok": False, "verdict": "السجل مش موسوم بسنة دراسية"}
    if not str(requested_year or "").strip():
        return {"ok": True, "year": year, "verdict": f"السجل من سنة {year} بس"}
    if _norm(year) != _norm(requested_year):
        return {"ok": False, "blocked": True, "record_year": year,
                "verdict": f"السجل من {year} والطلب على {requested_year} — ممنوع الخلط"}
    return {"ok": True, "year": year, "verdict": f"السنة متطابقة: {year}"}


def year_trend(records) -> dict:
    """اتجاه الدرجات داخل سنة واحدة فقط (البند ١٢٣٠)."""
    rows = [r for r in (records or []) if str(r.get("academic_year") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش سجلات موسومة بسنة"}
    years = {}
    for r in rows:
        years.setdefault(str(r["academic_year"]), []).append(float(r.get("percent", 0)))
    mixed = len(years) > 1
    series = {y: [round(v, 1) for v in vals] for y, vals in years.items()}
    return {"ok": True, "series": series, "years": sorted(series),
            "mixed": mixed,
            "verdict": ("سلسلة مستقلة لكل سنة — ما يتقارنوش مع بعض" if mixed
                        else f"سنة واحدة ({sorted(series)[0]}) — الاتجاه محسوب جواها")}
