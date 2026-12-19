"""سند التصحيح: نطاق الاقتباس، فصل كلام الكتاب عن تفسير كيميت، نوع السند،
نسخة نموذج الإجابة، إثبات وزن كل معيار، وحدود الثقة والاختلاف بين مصححين.

البنود ٨٠٦–٨٢١ من دفعة ٧. القاعدة: الرقم النهائي مايتعلنش إلا لو كل قرار فيه مسنود،
ومعاه نوع سنده وثقته ونسخة النموذج اللي اتصحّح عليه.
"""
from __future__ import annotations

import hashlib
import re

from .proofcheck import _covered_by, _words

COMMENTARY_TAG = "[تفسير كيميت]"


def _sha(text: str) -> str:
    return hashlib.sha256(str(text or "").encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- ٨٠٦ نطاق الاقتباس

def citation_scope(citation: dict, question: dict) -> dict:
    """الاقتباس لازم يكون من نفس المادة والباب، مش من محتوى مجاور (البند ٨٠٦)."""
    c_subject = str(citation.get("subject") or "")
    c_chapter = str(citation.get("chapter") or "")
    q_subject = str(question.get("subject") or "")
    q_chapter = str(question.get("chapter") or "")
    if q_subject and c_subject and not _covered_by(_words(c_subject), q_subject, 0.6):
        return {"ok": False, "why": "المادة",
                "verdict": f"الاقتباس من مادة {c_subject} والسؤال في {q_subject} — مرفوض"}
    if q_chapter and c_chapter:
        c_nums = re.findall(r"\d+", c_chapter)
        q_nums = re.findall(r"\d+", q_chapter)
        if c_nums and q_nums and c_nums != q_nums:
            return {"ok": False, "why": "الباب",
                    "verdict": f"الاقتباس من {c_chapter} والسؤال في {q_chapter} — "
                               f"محتوى مجاور غير مرتبط"}
        if not (c_nums and q_nums) and not _covered_by(_words(c_chapter), q_chapter, 0.6):
            return {"ok": False, "why": "الباب",
                    "verdict": f"الاقتباس من {c_chapter} والسؤال في {q_chapter} — "
                               f"محتوى مجاور غير مرتبط"}
    if not c_subject and not c_chapter:
        return {"ok": False, "why": "مجهول",
                "verdict": "الاقتباس من غير مادة ولا باب — مش بيتعرض كسند"}
    return {"ok": True, "why": "", "verdict": "الاقتباس من نفس المادة والباب"}


# ---------------------------------------------------------------- ٨٠٧ الفصل

def evidence_block(quote: str, commentary: str = "", reference: str = "") -> dict:
    """نص الكتاب في حقل لوحده، وتفسير كيميت موسوم بوضوح (البند ٨٠٧)."""
    book = str(quote or "").strip()
    mine = str(commentary or "").strip()
    lines = []
    if book:
        lines.append(f"نص المنهج: «{book}»" + (f" — {reference}" if reference else ""))
    if mine:
        lines.append(f"{COMMENTARY_TAG} {mine}")
    mixed = bool(book and mine and mine in book)
    return {"book": book, "commentary": mine, "reference": reference,
            "lines": lines, "separated": not mixed,
            "verdict": ("الاقتباس والتفسير منفصلين" if not mixed
                        else "التفسير متخلّط في نص المنهج — لازم ينفصل قبل العرض")}


# ---------------------------------------------------------------- ٨٠٨ الاقتباس المبتور

_EXCEPTIONS = ("إلا", "الا", "ما عدا", "بشرط", "في حالة", "لا يجوز", "يستثنى",
               "غير أن", "لكن", "إلا إذا", "فقط", "باستثناء")


def complete_quote(paragraph: str, quote: str, context: int = 1) -> dict:
    """يوسّع الاقتباس للجملة اللي قبله واللي بعده ويكشف استثناءً قريب (البند ٨٠٨)."""
    body = str(paragraph or "")
    target = str(quote or "").strip()
    if not body or not target:
        return {"expanded": target, "has_exception": False, "cut": True,
                "verdict": "مفيش فقرة أصلية أتأكد منها — الاقتباس مش موثوق"}
    sentences = [s for s in re.split(r"(?<=[.!؟])\s+|\n+", body) if s.strip()]
    index = next((i for i, s in enumerate(sentences) if target in s), None)
    if index is None:
        return {"expanded": target, "has_exception": False, "cut": True,
                "verdict": "الاقتباس مش جزء من الفقرة — مرفوض"}
    lo = max(0, index - context)
    hi = min(len(sentences), index + context + 1)
    expanded = " ".join(s.strip() for s in sentences[lo:hi])
    outside = " ".join(sentences[:lo] + sentences[hi:])
    near = [w for w in _EXCEPTIONS if w in outside]
    cut = expanded != target
    if near:
        verdict = ("فيه استثناء أو قيد قريب من الاقتباس (" + "، ".join(near) +
                   ") — لازم يظهر مع الاقتباس قبل اعتماده")
    elif cut:
        verdict = "الاقتباس كان مبتور — اتوسّع للجملة اللي قبله واللي بعده"
    else:
        verdict = "الاقتباس كامل في سياقه"
    return {"expanded": expanded, "has_exception": bool(near), "exceptions": near,
            "cut": cut, "verdict": verdict}


# ---------------------------------------------------------------- ٨٠٩ نوع السند

_KIND_MARKS = (
    ("نص صريح", ("«", "»", '"', "ينص", "نص الكتاب", "حرفيًا")),
    ("قاعدة تطبيقية", ("قاعدة", "قواعد", "شرط", "إجراء", "نظام التصحيح")),
    ("استنتاج", ("إذن", "يعني", "ومنه", "يُستنتج", "بناءً", "لذلك")),
)


def basis_kind(text: str, kind: str | None = None) -> str:
    """يصنّف السند: نص صريح، قاعدة تطبيقية، أو استنتاج (البند ٨٠٩)."""
    if kind:
        return kind
    body = str(text or "")
    for name, marks in _KIND_MARKS:
        if any(mark in body for mark in marks):
            return name
    return "استنتاج"


def label_basis(text: str, kind: str | None = None) -> dict:
    """يضع نوع السند جوهي قرار التصحيح، ومبيدّعيش نص صريح من غير نص."""
    resolved = basis_kind(text, kind)
    if resolved == "نص صريح" and not any(m in str(text) for m in ("«", "»", '"', "ينص")):
        return {"kind": "استنتاج", "explicit": False,
                "verdict": "مفيش نص منقول حرفيًا — السند استنتاج مش نص صريح"}
    return {"kind": resolved, "explicit": resolved == "نص صريح",
            "verdict": f"نوع السند: {resolved}"}


# ---------------------------------------------------------------- ٨١٠ مصدر النموذج

KEY_KINDS = {"رسمي": 1.0, "مستخلص": 0.8, "مولّد": 0.5}


def key_authority(source: str, kind: str) -> dict:
    """نموذج الإجابة الرسمي مش زي المستخلص ولا المولّد (البند ٨١٠)."""
    weight = KEY_KINDS.get(kind)
    if weight is None:
        return {"known": False, "kind": kind, "weight": 0.0, "decisive": False,
                "verdict": f"نوع نموذج الإجابة «{kind}» مش معروف — مفيش تصحيح حاسم بيه"}
    decisive = weight >= 0.8
    label = {"رسمي": "نموذج رسمي", "مستخلص": "مستخلص من المنهج (مش رسمي)",
             "مولّد": "نموذج مولّد"}[kind]
    return {"known": True, "kind": kind, "weight": weight, "decisive": decisive,
            "source": source, "label": label,
            "verdict": f"الدرجة على {label} من {source}" + ("" if decisive
                       else " — مش حاسم، بيتراجع مع النموذج الرسمي")}


# ---------------------------------------------------------------- ٨١١ نسخة النموذج

def stamp_key(key_text: str, version: int | str) -> dict:
    """رقم إصدار وبصمة محتوى لكل نموذج تصحيح (البند ٨١١)."""
    return {"version": str(version), "sha256": _sha(key_text), "length": len(str(key_text or ""))}


def record_change(history, stamp: dict, note: str = "", changed: str = "") -> dict:
    """يسجل التغيير وأثره، والنسخة القديمة بتفضل معروفة."""
    rows = list(history or [])
    rows.append({"version": stamp["version"], "sha256": stamp["sha256"],
                 "note": note, "changed": changed})
    previous = rows[-2] if len(rows) > 1 else None
    verdict = (f"النموذج اتغيّر من إصدار {previous['version']} لإصدار {stamp['version']}: {note}"
               if previous else f"أول إصدار مسجّل: {stamp['version']}")
    return {"history": rows, "version": stamp["version"], "verdict": verdict}


# ---------------------------------------------------------------- ٨١٢ مقارنة نسختين

def diff_versions(old, new) -> dict:
    """اللي اتضاف واتشال واتغير وزنه بين نسختين من النموذج (البند ٨١٢)."""
    old_map = {c["name"]: c.get("weight", 0) for c in old or []}
    new_map = {c["name"]: c.get("weight", 0) for c in new or []}
    added = [n for n in new_map if n not in old_map]
    removed = [n for n in old_map if n not in new_map]
    reweighted = [{"name": n, "from": old_map[n], "to": new_map[n]}
                  for n in new_map if n in old_map and old_map[n] != new_map[n]]
    parts = []
    if added:
        parts.append("اتضاف: " + "، ".join(added))
    if removed:
        parts.append("اتشال: " + "، ".join(removed))
    if reweighted:
        parts.append("وزنه اتغير: " + "، ".join(
            f"{r['name']} ({r['from']}←{r['to']})" for r in reweighted))
    return {"added": added, "removed": removed, "reweighted": reweighted,
            "changed": bool(parts),
            "verdict": "؛ ".join(parts) if parts else "مفيش فرق بين النسختين"}


# ---------------------------------------------------------------- ٨١٣ وزن المعيار

def weight_evidence(criteria) -> dict:
    """كل معيار معاه وزنه الرقمي ومصدره، وإلا يبان توزيع تدريبي (البند ٨١٣)."""
    rows = []
    for item in criteria:
        weight = item.get("weight")
        source = str(item.get("source") or "").strip()
        proven = weight is not None and bool(source)
        rows.append({"name": item.get("name") or item.get("text") or "",
                     "weight": weight, "source": source, "proven": proven})
    unproven = [r["name"] for r in rows if not r["proven"]]
    if unproven:
        verdict = ("مفيش سند لوزن: " + "، ".join(unproven) +
                   " — يتعرض كتوزيع تدريبي مش كنص رسمي")
    else:
        verdict = f"كل الأوزان ({len(rows)}) مسنودة من مصدرها"
    return {"rows": rows, "unproven": unproven, "verdict": verdict}


# ---------------------------------------------------------------- ٨١٤ الدرجة غير المحسومة

def evidence_gate(decisions, min_evidence: int = 2) -> dict:
    """قرار من غير الحد الأدنى من الأدلة بيبقى «غير محسوم» مش درجة (البند ٨١٤)."""
    weak = []
    for item in decisions:
        evidence = item.get("evidence") or []
        if len(evidence) < min_evidence:
            weak.append({"item": item.get("item") or item.get("text") or "",
                         "evidence": len(evidence)})
    if weak:
        names = "، ".join(w["item"] for w in weak)
        return {"decided": False, "weak": weak, "score": None,
                "verdict": f"غير محسوم: {names} — أدلته أقل من {min_evidence}"}
    return {"decided": True, "weak": [], "verdict": f"كل القرارات ({len(decisions)}) مسنودة"}


# ---------------------------------------------------------------- ٨١٥ تناقض الأدلة

def evidence_consistency(accept_refs, reject_refs) -> dict:
    """نفس المرجع مينفعش يثبت القبول والرفض في نفس الوقت (البند ٨١٥)."""
    accept = {str(r).strip() for r in accept_refs or [] if str(r).strip()}
    reject = {str(r).strip() for r in reject_refs or [] if str(r).strip()}
    both = sorted(accept & reject)
    if both:
        return {"consistent": False, "shared": both,
                "verdict": "نفس المرجع (" + "، ".join(both) +
                           ") مستخدم لإثبات الصحة والخطأ — الدرجة مش معتمدة"}
    return {"consistent": True, "shared": [],
            "verdict": "دليل القبول ودليل الرفض مستقلين"}


# ---------------------------------------------------------------- ٨١٦–٨١٧ الثقة

def confidence_rows(rows) -> dict:
    """ثقة لكل بند بتتعرض جنبه، والدرجة مكانها مايتغيّرش (البند ٨١٦)."""
    out = []
    for row in rows:
        conf = row.get("confidence")
        conf = 0.0 if conf is None else max(0.0, min(1.0, float(conf)))
        out.append({"item": row.get("item") or row.get("text") or "",
                    "score": row.get("score"), "confidence": conf,
                    "label": "عالية" if conf >= 0.8 else "متوسطة" if conf >= 0.5 else "منخفضة"})
    low = [r["item"] for r in out if r["confidence"] < 0.5]
    return {"rows": out, "low": low,
            "verdict": ("ثقة منخفضة في: " + "، ".join(low)) if low
                       else f"الثقة معروضة جنب {len(out)} بند"}


def confidence_gate(confidence: float, threshold: float = 0.7,
                    decisive: bool = True) -> dict:
    """قرار حاسم بثقة أقل من العتبة مايتعتمدش (البند ٨١٧)."""
    value = max(0.0, min(1.0, float(confidence)))
    if decisive and value < threshold:
        return {"allowed": False, "confidence": value, "threshold": threshold,
                "verdict": f"الثقة {value:.2f} أقل من {threshold:.2f} — "
                           f"الخصم الحاسم موقوف لحد مراجعة"}
    return {"allowed": True, "confidence": value, "threshold": threshold,
            "verdict": f"الثقة {value:.2f} كافية للقرار"}


# ---------------------------------------------------------------- ٨١٨ حد الدرجة

def near_threshold(items, threshold: float, margin: float = 1.0) -> dict:
    """البنود اللي إعادة فحصها ممكن تغيّر النتيجة النهائية (البند ٨١٨)."""
    total = sum(float(i.get("score") or 0) for i in items)
    flippable = []
    for item in items:
        score = float(item.get("score") or 0)
        top = float(item.get("max") or 0)
        if abs((total - score) - threshold) <= margin or abs(total - threshold) <= margin:
            flippable.append({"item": item.get("item") or item.get("text") or "",
                              "score": score, "max": top})
    if flippable:
        names = "، ".join(f["item"] for f in flippable)
        return {"near": True, "flippable": flippable, "total": total,
                "verdict": f"النتيجة على حد {threshold:g} — أعِد فحص: {names} قبل الإعلان"}
    return {"near": False, "flippable": [], "total": total,
            "verdict": f"النتيجة {total:g} بعيدة عن حد {threshold:g}"}


# ---------------------------------------------------------------- ٨١٩–٨٢٠ مصححان

def two_graders(first: dict, second: dict) -> dict:
    """مسارين مستقلين، والاختلاف لازم يتعالج قبل الإعلان (البند ٨١٩)."""
    keys = set(first) | set(second)
    disagree = [k for k in sorted(keys) if first.get(k) != second.get(k)]
    if disagree:
        return {"agree": False, "disagreements": disagree,
                "verdict": "اختلاف بين المصححين في: " + "، ".join(disagree) +
                           " — لازم يتحلّ قبل إعلان الدرجة"}
    return {"agree": True, "disagreements": [],
            "verdict": f"المصححان متفقان على {len(keys)} بند"}


def explain_disagreement(first: dict, second: dict, reasons: dict | None = None) -> dict:
    """سبب الاختلاف: فهم السؤال، المرجع، أو تقدير الصياغة (البند ٨٢٠)."""
    reasons = reasons or {}
    rows = []
    for key in sorted(set(first) | set(second)):
        if first.get(key) == second.get(key):
            continue
        why = reasons.get(key)
        if why is None:
            why = "تقدير الصياغة"
        rows.append({"item": key, "first": first.get(key), "second": second.get(key),
                     "cause": why})
    if not rows:
        return {"rows": [], "verdict": "مفيش اختلاف يحتاج تفسير"}
    causes = sorted({r["cause"] for r in rows})
    return {"rows": rows, "causes": causes,
            "verdict": "سبب الاختلاف: " + "، ".join(causes)}


# ---------------------------------------------------------------- ٨٢١ القواعد الحتمية

def deterministic_rules(criteria) -> dict:
    """يحوّل اللي ينفع لقاعدة حتمية، ويسيب للموديل البنود اللي مش قابلة للحسم (٨٢١)."""
    fixed, judged = [], []
    for item in criteria:
        name = item.get("name") or item.get("text") or ""
        rule = str(item.get("rule") or "").strip()
        if rule:
            fixed.append({"name": name, "rule": rule})
        else:
            judged.append({"name": name, "why": "مفيش قاعدة حتمية — يحتاج تفسير"})
    verdict = (f"{len(fixed)} قاعدة حتمية، {len(judged)} بند يحتاج تفسير الموديل"
               if judged else f"كل البنود ({len(fixed)}) قواعد حتمية")
    return {"fixed": fixed, "judged": judged, "verdict": verdict}
