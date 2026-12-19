"""قوالب الأسئلة وتكرارها: أركان القياس، المطالب الحديثية، موضع الاستشهاد،
الفروق المذهبية، مصفوفة أنواع المسائل، اختيار القانون، تفسير الجدول، توقع تغيير شرط،
كشف الاستنساخ الدلالي والمعكوس، بصمة العملية، اختلاف الجواب المتخفي، التنوع الحقيقي،
واختلاف الكلمة الواحدة.

بنود دفعة ٩ (high): ١١٣٧–١١٦٢.
"""
from __future__ import annotations

import hashlib
import re

QIYAS = ("أصل", "فرع", "حكم", "علة")

HADITH_DEMANDS = ("عزو", "إسناد", "حكم", "شرح غريب", "فقه الحديث")

PROBLEM_TYPES = ("تعويض", "مقارنة", "استنتاج", "رسم", "تحويل", "إثبات")

_DIACRITICS = re.compile(r"[\u064b-\u0652\u0670]")
_STOP = {"في", "من", "على", "إلى", "الى", "عن", "أن", "ان", "ما", "لا", "هو", "هي", "ثم"}


def _tokens(text: str) -> set:
    clean = _DIACRITICS.sub("", str(text or "")).replace("أ", "ا").replace("إ", "ا")
    clean = clean.replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    words = re.findall(r"[\u0621-\u064a]+", clean)
    return {w for w in words if len(w) > 2 and w not in _STOP}


# ------------------------------------------------------------- ١١٣٧ القياس

def qiyas_pillars(record: dict) -> dict:
    """الأصل والفرع والحكم والعلة بأركان منفصلة ومصادرها (البند ١١٣٧)."""
    missing = [k for k in QIYAS if not str(record.get(k) or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "أركان ناقصة: " + "، ".join(missing)}
    unsourced = [k for k in QIYAS if not str(record.get(f"مصدر_{k}") or "").strip()]
    if unsourced:
        return {"ok": False, "unsourced": unsourced,
                "verdict": "أركان من غير مصدر: " + "، ".join(unsourced)}
    return {"ok": True, "pillars": list(QIYAS), "verdict": "أركان القياس الأربعة ثابتة بمصادرها"}


# ------------------------------------------------------------- ١١٣٨ الحديث

def hadith_demands(question: dict, answer: dict) -> dict:
    """نوع المطلب الحديثي محدد، وإجابته مربوطة بمراجعها (البند ١١٣٨)."""
    demand = str(question.get("demand") or "").strip()
    if demand not in HADITH_DEMANDS:
        return {"ok": False, "verdict": f"نوع المطلب غير محدد ({demand or 'فاضي'})"}
    refs = answer.get("references") or []
    if not refs:
        return {"ok": False, "verdict": f"إجابة {demand} من غير مراجع"}
    bare = [r for r in refs if not str(r.get("source") or "").strip()]
    if bare:
        return {"ok": False, "bare": len(bare),
                "verdict": f"{len(bare)} مرجع في إجابة {demand} من غير مصدر"}
    return {"ok": True, "demand": demand, "refs": len(refs),
            "verdict": f"مطلب {demand} وإجابته مربوطة بـ{len(refs)} مرجع"}


# ------------------------------------------------------------- ١١٤٠ الاستشهاد

def citation_question(link: dict) -> dict:
    """نص الشاهد والجزء المستدل به والقاعدة، وسؤال يطلب الموضع من غير كشف (البند ١١٤٠)."""
    missing = [f for f in ("witness", "evidence_part", "rule") if not str(link.get(f) or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "ربط ناقص: " + "، ".join(missing)}
    if str(link.get("witness")) in str(link.get("stem", "")):
        return {"ok": False, "reveals_answer": True,
                "verdict": "نص الشاهد ظاهر في السؤال — الإجابة مكشوفة"}
    return {"ok": True,
            "stem": f"حدد موضع الدلالة في: {link['witness'][:40]}…",
            "answer": link["evidence_part"], "rule": link["rule"],
            "verdict": "سؤال استشهاد بموضع الدلالة من غير كشف"}


# ------------------------------------------------------------- ١١٤١ الفروق

def madhhab_difference(record: dict) -> dict:
    """مسألة مشتركة مع اتفاق واختلاف من مراجع معتمدة، وسؤال على نقطة واحدة (البند ١١٤١)."""
    issue = str(record.get("issue") or "").strip()
    if not issue:
        return {"ok": False, "verdict": "مفيش مسألة مشتركة"}
    differences = list(record.get("differences") or [])
    if not differences:
        return {"ok": False, "verdict": "مفيش أوجه اختلاف مسجلة"}
    bad = [d for d in differences
           if not str(d.get("condition") or "").strip() or not str(d.get("source") or "").strip()]
    if bad:
        return {"ok": False, "bad": len(bad),
                "verdict": "أوجه اختلاف من غير شرط أو مصدر"}
    point = differences[0]
    return {"ok": True, "issue": issue,
            "stem": f"ما نقطة الخلاف في {issue}؟",
            "answer": point.get("text", ""), "condition": point["condition"],
            "verdict": f"سؤال على نقطة خلاف واحدة من {len(differences)} بشروطها"}


# ------------------------------------------------------------- ١١٤٣–١١٤٨ العلوم

def problem_matrix(items) -> dict:
    """تصنيف المسائل وحساب عدد الأسئلة لكل نوع (البند ١١٤٣)."""
    counts = {t: 0 for t in PROBLEM_TYPES}
    unknown = []
    for item in items or []:
        kind = item.get("type")
        if kind in counts:
            counts[kind] += 1
        else:
            unknown.append(item.get("id"))
    if unknown:
        return {"ok": False, "unknown": unknown,
                "verdict": f"{len(unknown)} مسألة من غير نوع معروف"}
    total = sum(counts.values())
    if total == 0:
        return {"ok": False, "verdict": "مفيش مسائل في الفرع"}
    missing = [k for k, v in counts.items() if v == 0]
    return {"ok": not missing, "counts": counts, "missing": missing, "total": total,
            "verdict": (f"أنواع ناقصة: {'، '.join(missing)}" if missing
                        else f"{total} مسألة موزعة على الأنواع الستة")}


def law_selection(problem: dict) -> dict:
    """قائمة القوانين المنطبقة وشروط استخدامها، وسؤال تحديد القانون (البند ١١٤٥)."""
    laws = list(problem.get("laws") or [])
    if not laws:
        return {"ok": False, "verdict": "المسألة من غير قوانين مرتبطة"}
    bad = [l for l in laws if not str(l.get("condition") or "").strip()]
    if bad:
        return {"ok": False, "bad": len(bad),
                "verdict": "قوانين من غير شرط انطباق"}
    if not str(problem.get("answer_law") or "").strip():
        return {"ok": False, "verdict": "مفيش قانون صحيح محدد للإجابة"}
    chosen = next((l for l in laws if l.get("id") == problem["answer_law"]), None)
    if not chosen:
        return {"ok": False, "verdict": "القانون الصحيح مش من ضمن القوانين المرتبطة"}
    return {"ok": True, "laws": len(laws), "condition": chosen["condition"],
            "stem": "أي قانون ينطبق على المسألة وما شرط انطباقه؟",
            "verdict": f"سؤال اختيار قانون من {len(laws)} بشروط انطباقها"}


def table_question(table: dict, claim: dict) -> dict:
    """الجدول بيتحول لسجلات، والسؤال محدود بما تدعمه البيانات (البند ١١٤٨)."""
    rows = list(table.get("rows") or [])
    columns = list(table.get("columns") or [])
    if not rows or not columns:
        return {"ok": False, "verdict": "الجدول من غير صفوف أو أعمدة"}
    ragged = [i + 1 for i, row in enumerate(rows) if len(row) != len(columns)]
    if ragged:
        return {"ok": False, "ragged": ragged,
                "verdict": f"صفوف بعدد أعمدة مختلف: {ragged[0]}"}
    field = str(claim.get("column") or "")
    if field not in columns:
        return {"ok": False, "verdict": f"العمود {field} مش في الجدول"}
    index = columns.index(field)
    values = [row[index] for row in rows]
    if claim.get("value") not in values:
        return {"ok": False, "verdict": f"القيمة {claim.get('value')} مش مدعومة ببيانات الجدول"}
    return {"ok": True, "rows": len(rows), "values": values,
            "verdict": f"السؤال مدعوم بـ{len(rows)} صف في العمود {field}"}


def condition_change(example: dict) -> dict:
    """تغيير متغير واحد ونتيجته بقاعدة موثقة أو معادلة قابلة للتحقق (البند ١١٥٣)."""
    changed = example.get("changed") or []
    if len(changed) != 1:
        return {"ok": False, "verdict": f"لازم متغير واحد يتغير (جاي {len(changed)})"}
    if not str(example.get("rule") or "").strip():
        return {"ok": False, "verdict": "مفيش قاعدة موثقة للنتيجة"}
    if not example.get("verifiable"):
        return {"ok": False, "verdict": "النتيجة مش قابلة للتحقق بمعادلة أو قاعدة"}
    if not str(example.get("source") or "").strip():
        return {"ok": False, "verdict": "المثال من غير مصدر يسمح بتغيير المتغير"}
    return {"ok": True, "variable": changed[0], "rule": example["rule"],
            "stem": f"لو تغيّر {changed[0]} فقط، ما النتيجة؟",
            "verdict": f"حالة افتراضية واحدة على تغيير {changed[0]} بقاعدة موثقة"}


# ------------------------------------------------------------- ١١٥٦–١١٦٢ التكرار

def _fingerprint(text: str) -> str:
    return hashlib.sha1(" ".join(sorted(_tokens(text))).encode("utf-8")).hexdigest()[:12]


def semantic_clone(a: dict, b: dict, threshold: float = 0.7) -> dict:
    """تقارب دلالي محلي ببصمة نصية، والقرار للمراجع (البند ١١٥٦)."""
    left, right = _tokens(a.get("stem")), _tokens(b.get("stem"))
    if not left or not right:
        return {"ok": False, "verdict": "سؤال من غير نص كافي للمقارنة"}
    union = left | right
    score = round(len(left & right) / len(union), 3)
    if score >= float(threshold):
        return {"ok": False, "score": score, "needs_decision": True,
                "ids": [a.get("id"), b.get("id")],
                "verdict": f"تقارب {score:.2f} — قرار الدمج للمراجع"}
    return {"ok": True, "score": score, "verdict": f"تقارب {score:.2f} — مش مكرر"}


def reversed_question(a: dict, b: dict) -> dict:
    """سؤالان بيتبادلوا المقدمة والإجابة والمعلومة ثابتة (البند ١١٥٧)."""
    same_info = _tokens(a.get("stem")) & _tokens(b.get("answer", ""))
    swapped = (a.get("stem") and b.get("stem") and
               _tokens(a.get("stem")) == _tokens(b.get("answer", "")) and
               _tokens(b.get("stem")) == _tokens(a.get("answer", "")))
    if swapped or (same_info and a.get("answer") == b.get("stem")):
        return {"ok": False, "pair": [a.get("id"), b.get("id")], "warn": True,
                "verdict": "السؤالين معكوسين بنفس المعلومة — واحد يكفي"}
    return {"ok": True, "verdict": "مفيش عكس بين السؤالين"}


def operation_fingerprint(question: dict) -> dict:
    """بصمة المفهوم + فعل الطلب + نوع الناتج (البند ١١٥٨)."""
    concept = str(question.get("concept") or "").strip()
    verb = str(question.get("verb") or "").strip()
    output = str(question.get("output_kind") or "").strip()
    if not (concept and verb and output):
        return {"ok": False, "verdict": "البصمة ناقصة: مفهوم/فعل/ناتج"}
    return {"ok": True, "fingerprint": f"{concept}|{verb}|{output}",
            "verdict": f"بصمة العملية {concept}/{verb}/{output}"}


def group_by_operation(questions) -> dict:
    """مجموعات الأسئلة المتشابهة في العملية (البند ١١٥٨)."""
    groups = {}
    for question in questions or []:
        fp = operation_fingerprint(question)
        if not fp["ok"]:
            return {"ok": False, "bad": question.get("id"), "verdict": fp["verdict"]}
        groups.setdefault(fp["fingerprint"], []).append(question.get("id"))
    repeated = {k: v for k, v in groups.items() if len(v) > 1}
    return {"ok": True, "groups": groups, "repeated": repeated,
            "verdict": f"{len(groups)} عملية مستقلة، منها {len(repeated)} متكررة"}


def hidden_answer_diff(items) -> dict:
    """نفس المفهوم والفقرة بإجابات مختلفة: موضع الاختلاف (البند ١١٥٩)."""
    by_key = {}
    for item in items or []:
        key = (item.get("concept"), item.get("paragraph_id"))
        by_key.setdefault(key, []).append(item)
    conflicts = []
    for key, group in by_key.items():
        answers = {str(i.get("answer", "")).strip() for i in group}
        if len(answers) > 1:
            conflicts.append({"concept": key[0], "paragraph": key[1],
                              "answers": sorted(answers),
                              "ids": [i.get("id") for i in group]})
    if conflicts:
        return {"ok": False, "conflicts": conflicts, "review": True,
                "verdict": f"{len(conflicts)} مفهوم بإجابات مختلفة على نفس الفقرة"}
    return {"ok": True, "conflicts": [], "verdict": "مفيش اختلاف جواب متخفي"}


def true_diversity(items) -> dict:
    """عدد المجموعات المستقلة الحقيقي مقابل عدد الأسئلة (البند ١١٦٠)."""
    rows = list(items or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش أسئلة"}
    keys = set()
    for item in rows:
        keys.add((item.get("concept"), item.get("demand"), item.get("response_mode")))
    ratio = round(len(keys) / len(rows), 3)
    return {"ok": ratio >= 0.6, "total": len(rows), "distinct": len(keys), "ratio": ratio,
            "verdict": f"{len(keys)} مجموعة مستقلة من {len(rows)} سؤال (تنوع {ratio:.0%})"}


def word_diff_review(a: str, b: str) -> dict:
    """الكلمات المختلفة بين زوج متقارب، وقرار المراجع في أثرها (البند ١١٦٢)."""
    left, right = str(a or "").split(), str(b or "").split()
    diff = [w for w in left if w not in right] + [w for w in right if w not in left]
    if not diff:
        return {"ok": True, "diff": [], "verdict": "النصين متطابقين لفظًا"}
    return {"ok": False, "diff": diff[:8], "needs_decision": True,
            "verdict": "اختلاف في: " + "، ".join(diff[:8]) + " — المراجع يحدد أثره"}
