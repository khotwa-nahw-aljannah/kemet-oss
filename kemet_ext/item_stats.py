"""إحصاء السؤال: الصعوبة بالتجربة، التمييز، المشتتات، الفشل الشامل، تباين الصعوبة،
المتشابهات، حدود كل مادة، فاصل الثقة، توازن المجهود المعرفي، الغموض، قوالب الإعراب،
ومولّد سؤال التخريج.

بنود دفعة ٩ (high): ١١١١–١١٣٦.
"""
from __future__ import annotations

import math

MIN_SAMPLE = 30

COGNITIVE = ("استرجاع", "استدلال", "تطبيق", "تركيب")

IRAB_PARTS = ("الوظيفة", "العامل", "العلامة", "نوع العلامة")


def difficulty_rate(correct: int, attempts: int, measured_at: str = "",
                    min_attempts: int = MIN_SAMPLE) -> dict:
    """نسبة الإجابات الصحيحة مع حجم العينة وتاريخ القياس (البند ١١١١)."""
    if int(attempts) < int(min_attempts):
        return {"ok": False, "attempts": int(attempts), "min": int(min_attempts),
                "verdict": f"العينة {attempts} أقل من {min_attempts} — مفيش تصنيف صعوبة"}
    if int(correct) > int(attempts) or int(correct) < 0:
        return {"ok": False, "verdict": "عدد الإجابات الصحيحة مش منطقي مع عدد المحاولات"}
    rate = round(int(correct) / int(attempts), 4)
    level = "سهل" if rate >= 0.8 else "متوسط" if rate >= 0.4 else "صعب"
    return {"ok": True, "rate": rate, "level": level, "attempts": int(attempts),
            "measured_at": measured_at or "غير مسجل",
            "verdict": f"نسبة {rate:.0%} على {attempts} محاولة — {level}"}


def discrimination(top_correct: int, top_n: int, bottom_correct: int, bottom_n: int,
                   weak_below: float = 0.2) -> dict:
    """فرق النجاح بين الشريحة العليا والدنيا (البند ١١١٢)."""
    if int(top_n) <= 0 or int(bottom_n) <= 0:
        return {"ok": False, "verdict": "شريحة من غير محاولات — مفيش تمييز"}
    top = int(top_correct) / int(top_n)
    bottom = int(bottom_correct) / int(bottom_n)
    index = round(top - bottom, 4)
    if index < float(weak_below):
        return {"ok": False, "index": index, "weak": True,
                "verdict": f"تمييز ضعيف ({index:.2f}) — السؤال مش بيفرّق بين المستويات"}
    return {"ok": True, "index": index, "verdict": f"تمييز {index:.2f}"}


def distractor_analysis(counts: dict, key: str) -> dict:
    """المشتت اللي بيتفوق على المفتاح بيرجع للمراجعة (البند ١١١٣)."""
    if not counts or key not in counts:
        return {"ok": False, "verdict": "توزيع الاختيارات ناقص أو المفتاح مش موجود"}
    total = sum(int(v) for v in counts.values())
    if total <= 0:
        return {"ok": False, "verdict": "مفيش اختيارات مسجلة"}
    key_share = int(counts[key]) / total
    higher = {k: v for k, v in counts.items() if k != key and int(v) > int(counts[key])}
    if higher:
        return {"ok": False, "key_share": round(key_share, 3), "higher": higher, "review": True,
                "verdict": "مشتت بيتجاوب أكتر من المفتاح: " + "، ".join(sorted(higher))}
    return {"ok": True, "key_share": round(key_share, 3),
            "verdict": f"المفتاح بيتجاوب أكتر من كل مشتت ({key_share:.0%})"}


def global_failure(question_error: float, cohort_average: float,
                   ratio_limit: float = 1.8) -> dict:
    """فشل السؤال الشامل مقابل متوسط أسئلة الفكرة نفسها (البند ١١١٤)."""
    if float(cohort_average) <= 0:
        return {"ok": False, "verdict": "متوسط المجموعة غير صالح للمقارنة"}
    ratio = float(question_error) / float(cohort_average)
    if ratio >= float(ratio_limit):
        return {"ok": False, "ratio": round(ratio, 2), "paused": True,
                "verdict": f"خطأ {ratio:.1f}× المتوسط — السؤال بيتوقف ويتبعت للمراجع"}
    return {"ok": True, "ratio": round(ratio, 2), "verdict": f"خطأ {ratio:.1f}× المتوسط — مقبول"}


def difficulty_spread(levels: dict, target: dict, tolerance: float = 0.1) -> dict:
    """تباين الصعوبة داخل المجموعة مقابل نسب المحرر (البند ١١١٩)."""
    if not target:
        return {"ok": False, "verdict": "مفيش نسب مستهدفة من محرر الاختبار"}
    total = sum(int(v) for v in levels.values()) or 1
    drift = {}
    for level, wanted in target.items():
        actual = int(levels.get(level, 0)) / total
        if abs(actual - float(wanted)) > float(tolerance):
            drift[level] = {"target": float(wanted), "actual": round(actual, 3)}
    if drift:
        return {"ok": False, "drift": drift,
                "verdict": "انحراف عن النسب المستهدفة في: " + "، ".join(sorted(drift))}
    return {"ok": True, "drift": {}, "verdict": "التوزيع مطابق للنسب المستهدفة"}


def confusion_index(pair_item: dict, single_items: dict) -> dict:
    """الخلط بين مفهومين متشابهين (البند ١١٢١)."""
    if len(pair_item.get("concepts") or []) != 2:
        return {"ok": False, "verdict": "السؤال مش محدد زوج مفهومين"}
    if not single_items:
        return {"ok": False, "verdict": "مفيش أسئلة مستقلة لكل مفهوم — مفيش مقارنة"}
    pair_rate = float(pair_item.get("rate", 0))
    singles = [float(v) for v in single_items.values()]
    if not singles:
        return {"ok": False, "verdict": "مفيش أداء مسجل للمفاهيم"}
    average = sum(singles) / len(singles)
    if pair_rate + 0.2 < average:
        return {"ok": False, "pair_rate": pair_rate, "average": round(average, 3),
                "verdict": f"أداء الزوج ({pair_rate:.2f}) أقل من المفرد ({average:.2f}) — خلط مشترك"}
    return {"ok": True, "pair_rate": pair_rate, "average": round(average, 3),
            "verdict": "مفيش خلط واضح بين المفهومين"}


def category_thresholds(stats: dict, min_sample: int = MIN_SAMPLE) -> dict:
    """حدود تنبيه منفصلة لكل مادة ونوع سؤال (البند ١١٢٢)."""
    ready, thin = {}, {}
    for name, bucket in (stats or {}).items():
        attempts = int(bucket.get("attempts", 0))
        if attempts < int(min_sample):
            thin[name] = attempts
            continue
        ready[name] = round(int(bucket.get("correct", 0)) / attempts, 3)
    if thin:
        return {"ok": False, "thresholds": ready, "thin": thin,
                "verdict": "فئات عينتها صغيرة: " + "، ".join(sorted(thin))}
    return {"ok": True, "thresholds": ready, "thin": {},
            "verdict": f"حدود محسوبة لكل فئة ({len(ready)}) على حدة"}


def confidence_interval(correct: int, attempts: int, z: float = 1.96,
                        min_sample: int = MIN_SAMPLE) -> dict:
    """فاصل ثقة لنسبة الإجابة الصحيحة، ومفيش تصنيف نهائي قبل العينة (البند ١١٢٣)."""
    n = int(attempts)
    if n <= 0:
        return {"ok": False, "verdict": "مفيش محاولات"}
    p = int(correct) / n
    half = float(z) * math.sqrt(max(p * (1 - p), 0) / n)
    low, high = max(0.0, p - half), min(1.0, p + half)
    final = n >= int(min_sample)
    return {"ok": final, "rate": round(p, 4), "low": round(low, 4), "high": round(high, 4),
            "attempts": n, "final": final,
            "verdict": (f"نسبة {p:.0%} بفاصل [{low:.0%}–{high:.0%}] على {n} محاولة"
                        + ("" if final else " — التصنيف مش نهائي قبل بلوغ العينة"))}


def cognitive_balance(items, chapter: str = "") -> dict:
    """توزيع العمليات المعرفية في الباب (البند ١١٢٤)."""
    counts = {k: 0 for k in COGNITIVE}
    unknown = []
    for item in items or []:
        kind = item.get("cognitive")
        if kind in counts:
            counts[kind] += 1
        else:
            unknown.append(item.get("id"))
    if unknown:
        return {"ok": False, "unknown": unknown,
                "verdict": f"{len(unknown)} سؤال من غير وسم عملية معرفية"}
    total = sum(counts.values())
    if total == 0:
        return {"ok": False, "verdict": "مفيش أسئلة في الباب"}
    missing = [k for k, v in counts.items() if v == 0]
    if missing:
        return {"ok": False, "counts": counts, "missing": missing,
                "verdict": "الباب من غير " + "، ".join(missing)}
    return {"ok": True, "counts": counts,
            "verdict": "الباب فيه العمليات الأربع: " + "، ".join(f"{k} {v}" for k, v in counts.items())}


AMBIGUITY_MARKS = ("مش واضح", "غير واضح", "أكتر من إجابة", "اكتر من اجابة", "فهمت غلط",
                   "المطلوب مش محدد", "السؤال ملخبط")


def ambiguity_check(complaints) -> dict:
    """اعتراضات الطلاب اللي بتشير لفهم مختلف للمطلوب (البند ١١٢٩)."""
    rows = list(complaints or [])
    flagged = [c for c in rows if any(m in str(c.get("text", "")) for m in AMBIGUITY_MARKS)]
    if flagged:
        return {"ok": False, "flagged": len(flagged), "paused": True, "review": True,
                "verdict": f"{len(flagged)} اعتراض بيشير لغموض — التصنيف «صعب» بيتوقف للمراجعة"}
    return {"ok": True, "flagged": 0, "verdict": "مفيش اعتراض غموض"}


def irab_faces(word: str, faces) -> dict:
    """لكل كلمة مستهدفة أوجه مقبولة بشروطها (البند ١١٣١)."""
    rows = list(faces or [])
    if not str(word or "").strip():
        return {"ok": False, "verdict": "مفيش كلمة مستهدفة"}
    if not rows:
        return {"ok": False, "verdict": f"الكلمة {word} من غير أوجه إعرابية"}
    missing = [i + 1 for i, f in enumerate(rows) if not str(f.get("condition") or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "أوجه من غير شرط: " + "، ".join(str(m) for m in missing)}
    return {"ok": True, "word": word, "faces": len(rows),
            "verdict": f"{len(rows)} وجه إعرابي لكل واحد شرطه"}


def irab_answer(faces, chosen_context: str) -> dict:
    """الإجابة النموذجية تحدد السياق المرجّح ومترفضش الأوجه المعتمدة (البند ١١٣١)."""
    rows = list(faces or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش أوجه — مفيش إجابة نموذجية"}
    if not str(chosen_context or "").strip():
        return {"ok": False, "verdict": "الإجابة مش محددة السياق اللي بيرجّح وجه"}
    rejected = [f for f in rows if f.get("approved", True) and f.get("rejected")]
    if rejected:
        return {"ok": False, "rejected": len(rejected),
                "verdict": "الإجابة بترفض وجه معتمد — لازم تقبل الأوجه المعتمدة"}
    preferred = [f for f in rows if chosen_context in str(f.get("condition", ""))]
    return {"ok": True, "preferred": len(preferred),
            "verdict": f"السياق بيرجّح {len(preferred)} وجه من {len(rows)} مع قبول الباقي"}


def irab_context(verse: str, target: str, contextual_words) -> dict:
    """البيت أو الجملة كاملة مع الكلمة المستهدفة والكلمات المؤثرة (البند ١١٣٢)."""
    text = str(verse or "")
    if not text.strip() or str(target or "") not in text:
        return {"ok": False, "verdict": "البيت ناقص أو الكلمة المستهدفة مش فيه"}
    words = [w for w in (contextual_words or []) if str(w.get("word") or "").strip()]
    unplaced = [w for w in words if "position" not in w]
    if unplaced:
        return {"ok": False, "unplaced": len(unplaced),
                "verdict": "كلمات مؤثرة من غير موقع مسجل"}
    return {"ok": True, "contextual": len(words),
            "verdict": f"البيت كامل و{len(words)} كلمة مؤثرة في مواقعها"}


def irab_grading(parts) -> dict:
    """الإعراب مقسّم لوظيفة وعامل وعلامة ونوع علامة، ولكل جزء درجته (البند ١١٣٣)."""
    rows = list(parts or [])
    names = [p.get("part") for p in rows]
    missing = [name for name in IRAB_PARTS if name not in names and name != "نوع العلامة"]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "أجزاء ناقصة في الإعراب: " + "، ".join(missing)}
    bad = [p for p in rows if not isinstance(p.get("points"), (int, float)) or p["points"] <= 0]
    if bad:
        return {"ok": False, "bad": len(bad),
                "verdict": "أجزاء من غير درجة موجبة"}
    return {"ok": True, "total": round(sum(float(p["points"]) for p in rows), 2),
            "parts": len(rows), "verdict": f"{len(rows)} جزء بمجموع {sum(float(p['points']) for p in rows):g} درجة"}


# ------------------------------------------------------------- ١١٣٦ التخريج

CHAIN = ("أصل", "فرع", "جامع", "حكم")


def takhreej_chain(record: dict) -> dict:
    """الأصل والفرع والجامع والحكم في سجل موثق (البند ١١٣٦)."""
    missing = [k for k in CHAIN if not str(record.get(k) or "").strip()]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "حلقات ناقصة في القياس: " + "، ".join(missing)}
    unreferenced = [k for k in CHAIN if not str(record.get(f"مرجع_{k}") or "").strip()]
    if unreferenced:
        return {"ok": False, "unreferenced": unreferenced,
                "verdict": "حلقات من غير مرجع: " + "، ".join(unreferenced)}
    return {"ok": True, "links": list(CHAIN), "verdict": "سلسلة القياس كاملة وموثقة"}


def takhreej_question(record: dict, link: str) -> dict:
    """سؤال بيطلب حلقة واحدة من العلاقة مع نموذج إجابة معتمد (البند ١١٣٦)."""
    chain = takhreej_chain(record)
    if not chain["ok"]:
        return {"ok": False, "blocked": True, "verdict": chain["verdict"]}
    if link not in CHAIN:
        return {"ok": False, "verdict": f"حلقة غير معروفة: {link}"}
    return {"ok": True, "link": link,
            "stem": f"حدد {link} في القياس: {record['أصل']} / {record['فرع']}",
            "answer": record[link], "reference": record.get(f"مرجع_{link}", ""),
            "verdict": f"سؤال على حلقة {link} بنموذج إجابة معتمد"}
