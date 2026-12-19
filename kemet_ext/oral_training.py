"""التدريب الشفهي: تمييز مشكلة النطق من مشكلة التسجيل، الشرح الشفهي، الإجابة المنظمة،
السؤال المفاجئ، القراءة من الذاكرة، التلخيص الشفهي، مقياس تطور النطق، تمييز نهاية
السؤال، تأكيد الكلمات الملتبسة، تحديد اللغة، ذاكرة النطق الشخصية، تدريب الكلمة الصعبة،
مؤشر موثوقية التفريغ، والتمييز السمعي.

بنود دفعة ١١ chatgpt (high): ١٣٧٥–١٤٠٠.
"""
from __future__ import annotations

import re

ANSWER_STRUCTURE = ("الحكم", "الدليل", "التعليل")

AR_LETTERS = re.compile(r"[\u0621-\u064a]")
EN_LETTERS = re.compile(r"[A-Za-z]")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def distinguish_noise(meta: dict) -> dict:
    """تمييز مشكلة النطق من مشكلة التسجيل (البند ١٣٧٥)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات تسجيل"}
    noise = float(meta.get("noise", 0))
    clarity = float(meta.get("clarity", 1))
    if noise > 0.5:
        return {"ok": True, "cause": "التسجيل",
                "advice": "سجّل في مكان أهدى وقرب الميكروفون",
                "verdict": "المشكلة في التسجيل مش في نطقك"}
    if clarity < 0.5:
        return {"ok": True, "cause": "النطق",
                "advice": "تدريب على مخارج الحروف في الكلمات الضعيفة",
                "verdict": "التسجيل سليم — المشكلة في وضوح النطق"}
    return {"ok": True, "cause": None, "verdict": "التسجيل والنطق سليمين"}


def explain_aloud_check(transcript: str, key_points) -> dict:
    """مدرب الشرح الشفهي بتغطية النقاط (البند ١٣٧٦)."""
    said = _norm(transcript)
    points = [str(p) for p in (key_points or []) if str(p).strip()]
    if not said:
        return {"ok": False, "verdict": "مفيش كلام مسموع"}
    if not points:
        return {"ok": False, "verdict": "مفيش نقاط للتقييم"}
    covered = [p for p in points if _norm(p) in said]
    missing = [p for p in points if p not in covered]
    return {"ok": not missing, "score": round(100.0 * len(covered) / len(points), 1),
            "missing": missing,
            "verdict": (f"شرحك غطى {len(covered)} من {len(points)} نقطة"
                        if missing else "شرحك غطى كل النقاط")}


def structured_answer_check(answer: str) -> dict:
    """مدرب الإجابة الشفهية المنظمة (البند ١٣٧٧)."""
    body = str(answer or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش إجابة"}
    order = []
    for part in ANSWER_STRUCTURE:
        idx = body.find(part)
        if idx >= 0:
            order.append((idx, part))
    present = [p for _, p in sorted(order)]
    missing = [p for p in ANSWER_STRUCTURE if p not in present]
    if not present:
        return {"ok": False, "missing": list(ANSWER_STRUCTURE),
                "verdict": "الإجابة مفيهاش حكم ولا دليل ولا تعليل — مش منظمة"}
    if missing:
        return {"ok": False, "present": present, "missing": missing,
                "verdict": "ناقص في الترتيب: " + "، ".join(missing)}
    expected = [p for p in ANSWER_STRUCTURE if p in present]
    if present != expected:
        return {"ok": False, "present": present, "order": expected,
                "verdict": "الترتيب غلط: " + " ثم ".join(expected)}
    return {"ok": True, "present": present, "verdict": "الإجابة مرتبة: حكم ثم دليل ثم تعليل"}


def sudden_question(follow_up: str, prepared) -> dict:
    """محاكي السؤال المفاجئ (البند ١٣٧٨)."""
    q = str(follow_up or "").strip()
    if not q:
        return {"ok": False, "verdict": "مفيش سؤال"}
    known = [str(p) for p in (prepared or []) if str(p).strip()]
    hit = [p for p in known if _norm(p) and _norm(p) in _norm(q)]
    if hit:
        return {"ok": True, "strategy": "ربط بالسؤال المحضَّر",
                "anchor": hit[0],
                "verdict": f"السؤال المفاجئ بيرجع للي حضرته: {hit[0]}"}
    return {"ok": True, "strategy": "اعترف بما تعرفه وابنِ خطوة",
            "steps": ("حدد المطلوب بدقة", "اذكر القاعدة العامة اللي تعرفها",
                      "طبّقها على الحالة الجديدة"),
            "verdict": "مفيش ربط مباشر — ابدأ بالقاعدة العامة"}


def recite_from_memory(expected: str, recalled: str) -> dict:
    """مدرب القراءة من الذاكرة (البند ١٣٨٢)."""
    exp = _norm(expected).split()
    got = _norm(recalled).split()
    if not exp or not got:
        return {"ok": False, "verdict": "محتاج النص الأصلي والمقروء"}
    matched = sum(1 for a, b in zip(exp, got) if a == b)
    coverage = round(len(got) / len(exp), 2)
    accuracy = round(matched / max(len(exp), len(got)), 2)
    return {"ok": accuracy >= 0.8 and coverage >= 0.8,
            "coverage": coverage, "accuracy": accuracy,
            "verdict": f"تغطية {coverage:.0%} ودقة {accuracy:.0%}"}


def oral_summary_check(summary: str, main_ideas) -> dict:
    """اختبار التلخيص الشفهي (البند ١٣٨٣)."""
    said = _norm(summary)
    ideas = [str(i) for i in (main_ideas or []) if str(i).strip()]
    if not said:
        return {"ok": False, "verdict": "مفيش ملخص"}
    if not ideas:
        return {"ok": False, "verdict": "مفيش أفكار أساسية للمقارنة"}
    covered = [i for i in ideas if _norm(i) in said]
    missing = [i for i in ideas if i not in covered]
    return {"ok": not missing, "covered": covered, "missing": missing,
            "verdict": (f"ملخصك غطى {len(covered)} من {len(ideas)} فكرة"
                        if missing else "ملخصك غطى كل الأفكار الأساسية")}


def pronunciation_trend(history) -> dict:
    """مقياس موضوعي لتطور النطق بمرور الوقت (البند ١٣٨٥)."""
    rows = [h for h in (history or []) if h.get("score") is not None]
    if len(rows) < 2:
        return {"ok": False, "verdict": "محتاج قياسين على الأقل لحساب التطور"}
    scores = [float(h["score"]) for h in rows]
    diff = round(scores[-1] - scores[0], 2)
    trend = "تحسن" if diff > 0.05 else ("تراجع" if diff < -0.05 else "ثبات")
    return {"ok": True, "first": scores[0], "last": scores[-1], "diff": diff, "trend": trend,
            "verdict": f"{trend}: من {scores[0]:.0%} لـ{scores[-1]:.0%}"}


def end_of_question(events) -> dict:
    """تمييز نهاية السؤال قبل بدء المعالجة (البند ١٣٨٧)."""
    rows = list(events or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش أحداث صوت"}
    silence = 0.0
    for e in rows:
        if str(e.get("kind")) == "silence":
            silence += float(e.get("seconds", 0))
        elif str(e.get("kind")) == "speech":
            silence = 0.0
    ended = silence >= 0.8
    return {"ok": True, "ended": ended, "silence": round(silence, 2),
            "verdict": ("الطالب خلص كلامه — ينفع أبدأ" if ended
                        else "لسه بيتكلم أو الوقفة قصيرة — أستنى")}


def ambiguous_words(candidates) -> dict:
    """تأكيد الكلمات الملتبسة في التفريغ (البند ١٣٨٩)."""
    rows = [str(c) for c in (candidates or []) if str(c).strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش كلمات مرشحة"}
    if len(rows) == 1:
        return {"ok": True, "word": rows[0], "needs_confirmation": False,
                "verdict": f"كلمة واحدة واضحة: {rows[0]}"}
    return {"ok": True, "word": None, "needs_confirmation": True,
            "options": rows[:4],
            "prompt": "أي كلمة قصدت؟ " + " / ".join(rows[:4]),
            "verdict": "في أكتر من احتمال — محتاج تأكيد قبل المعالجة"}


def detect_language(text: str) -> dict:
    """تحديد اللغة تلقائيًا في طلب مختلط (البند ١٣٩١)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    ar = len(AR_LETTERS.findall(body))
    en = len(EN_LETTERS.findall(body))
    if ar and en and min(ar, en) / max(ar, en) > 0.2:
        return {"ok": True, "lang": "مختلط", "ar": ar, "en": en,
                "verdict": "الطلب فيه عربي وإنجليزي — أفهمه كده وأجاوب بلغة السؤال الأساسية"}
    if ar >= en:
        return {"ok": True, "lang": "عربي", "ar": ar, "en": en, "verdict": "الطلب عربي"}
    return {"ok": True, "lang": "إنجليزي", "ar": ar, "en": en, "verdict": "الطلب إنجليزي"}


def pronunciation_memory(history) -> dict:
    """ذاكرة النطق الشخصية: أخطاء متكررة بمرور الوقت (البند ١٣٩٢)."""
    counts = {}
    for h in history or []:
        for e in (h.get("errors") or []):
            key = str(e).strip()
            if key:
                counts[key] = counts.get(key, 0) + 1
    if not counts:
        return {"ok": False, "verdict": "مفيش أخطاء نطق مسجلة"}
    repeated = {k: v for k, v in counts.items() if v > 1}
    top = max(counts.items(), key=lambda kv: kv[1])
    return {"ok": True, "counts": counts, "repeated": repeated, "top": top[0],
            "verdict": f"أكتر خطأ متكرر: {top[0]} ({top[1]} مرة)"}


def hard_word_drill(word: str, attempts) -> dict:
    """تدريب مخصص للكلمة اللي الطالب بيتعثر فيها (البند ١٣٩٣)."""
    w = str(word or "").strip()
    rows = [a for a in (attempts or []) if a.get("correct") is not None]
    if not w:
        return {"ok": False, "verdict": "مفيش كلمة محددة"}
    if not rows:
        return {"ok": False, "verdict": "مفيش محاولات على الكلمة دي"}
    wrong = [a for a in rows if not a["correct"]]
    if not wrong:
        return {"ok": True, "drill": False, "verdict": f"«{w}» بتتنطق صح — مفيش تدريب مطلوب"}
    steps = [f"اسمع «{w}» مرة", f"كررها ٣ مرات ببطء", "استخدمها في جملة"]
    return {"ok": True, "drill": True, "wrong": len(wrong), "steps": steps,
            "verdict": f"«{w}» محتاجة تدريب ({len(wrong)} محاولة خاطئة)"}


def transcript_confidence(confidence) -> dict:
    """مؤشر موثوقية التفريغ الصوتي (البند ١٣٩٤)."""
    try:
        value = float(confidence)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "قيمة ثقة غير صالحة"}
    if not 0 <= value <= 1:
        return {"ok": False, "verdict": "الثقة لازم تكون بين ٠ و١"}
    if value >= 0.9:
        band = "عالية"
    elif value >= 0.7:
        band = "متوسطة"
    else:
        band = "منخفضة"
    return {"ok": True, "value": value, "band": band,
            "confirm": value < 0.7,
            "verdict": f"موثوقية التفريغ {band}" + (" — محتاج تأكيد قبل التنفيذ" if value < 0.7 else "")}


def listening_discrimination(pairs) -> dict:
    """اختبار التمييز السمعي بين الأصوات (البند ١٤٠٠)."""
    rows = [p for p in (pairs or []) if str(p.get("heard") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش محاولات تمييز"}
    right = [p for p in rows if _norm(p.get("heard")) == _norm(p.get("expected"))]
    wrong = [p for p in rows if _norm(p.get("heard")) != _norm(p.get("expected"))]
    score = round(100.0 * len(right) / len(rows), 1)
    return {"ok": score >= 80.0, "score": score, "wrong": len(wrong),
            "verdict": f"تمييز سمعي {score}% ({len(right)} من {len(rows)})"}
