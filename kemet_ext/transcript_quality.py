"""جودة التفريغ والتقييم الصوتي: وضوح السؤال الصوتي، بداية التسجيل المبتورة، التداخل بين
الكلام والصمت، دقة التعرف على الكلمات، اختلاف التفريغ بين المزودين، الكلمات ذات الثقة
المنخفضة، السماع ثم التكرار، جودة الصوت قبل الإرسال، استمرارية الصوت، الوصف الصوتي
للرسم، الشرح السببي، التعريف بالمثال، التصحيح الذاتي، قراءة السؤال قبل الإجابة، شرح
المصطلح بالعامية، تحويل الكلام لنقاط، الشرح دون كتاب، وضوح المصطلح، التحسن بعد التوجيه،
ومحكمة جودة التقييم الصوتي.

بنود دفعة ١١ chatgpt (high): ١٤٤٨–١٤٩٥.
"""
from __future__ import annotations

import re

MIN_PAUSE = 0.8
MIN_AUDIO_SEC = 1.0
MAX_NOISE = 0.35


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def clear_spoken_question(transcript: str, has_subject: bool = False, has_demand: bool = False) -> dict:
    """مراجع وضوح السؤال الصوتي (البند ١٤٤٨)."""
    body = str(transcript or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش كلام"}
    words = body.split()
    if len(words) < 3:
        return {"ok": False, "need_clarify": True,
                "ask": "وضّح سؤالك في جملة واحدة: المادة والمطلوب",
                "verdict": "السؤال قصير جدًا — المقصود مش واضح"}
    if not (has_subject and has_demand):
        missing = [n for n, ok in (("المادة", has_subject), ("المطلوب", has_demand)) if not ok]
        return {"ok": False, "need_clarify": True, "missing": missing,
                "ask": "أي مادة؟ وإيه المطلوب بالظبط؟",
                "verdict": "ناقص: " + "، ".join(missing)}
    return {"ok": True, "need_clarify": False, "verdict": "السؤال الصوتي واضح"}


def truncated_start(audio: dict) -> dict:
    """كاشف بداية التسجيل المبتورة (البند ١٤٥٠)."""
    if not audio:
        return {"ok": False, "verdict": "مفيش بيانات تسجيل"}
    lead = float(audio.get("lead_silence", 0))
    energy = float(audio.get("first_energy", 0))
    if lead <= 0.05 and energy > 0.5:
        return {"ok": True, "truncated": True,
                "advice": "استنى نص ثانية بعد ما تبدأ التسجيل قبل الكلام",
                "verdict": "أول كلمة ممكن تكون ضاعت — البداية مبتورة"}
    return {"ok": True, "truncated": False, "verdict": "بداية التسجيل سليمة"}


def speech_silence_boundary(events) -> dict:
    """مراجع التداخل بين الكلام والصمت: الوقفة القصيرة مش نهاية (البند ١٤٥١)."""
    rows = list(events or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش أحداث صوت"}
    current, ended = 0.0, False
    for e in rows:
        if str(e.get("kind")) == "silence":
            current += float(e.get("seconds", 0))
            if current >= MIN_PAUSE:
                ended = True
        else:
            current, ended = 0.0, False
    return {"ok": True, "ended": ended, "last_pause": round(current, 2),
            "verdict": ("وقفة كافية — الكلام خلص" if ended
                        else "وقفة قصيرة — لسه بيتكلم")}


def word_accuracy(expected: str, transcript: str) -> dict:
    """مقياس دقة التعرف على الكلمات (البند ١٤٥٢)."""
    exp = _norm(expected).split()
    got = _norm(transcript).split()
    if not exp:
        return {"ok": False, "verdict": "مفيش نص مرجعي"}
    if not got:
        return {"ok": False, "verdict": "مفيش تفريغ"}
    correct = sum(1 for w in got if w in exp)
    wer = round(1 - correct / max(1, len(exp)), 3)
    return {"ok": wer <= 0.15, "wer": wer,
            "verdict": f"دقة التفريغ {100 - wer * 100:.0f}% (خطأ {wer:.0%})"}


def provider_disagreement(transcripts) -> dict:
    """مراجع اختلاف التفريغ بين المزودين (البند ١٤٥٣)."""
    rows = {str(k): str(v) for k, v in (transcripts or {}).items() if str(v).strip()}
    if len(rows) < 2:
        return {"ok": False, "verdict": "محتاج تفريغين من مزودين مختلفين"}
    normed = {k: _norm(v) for k, v in rows.items()}
    if len(set(normed.values())) == 1:
        return {"ok": True, "agree": True, "verdict": "المزودين متفقين — التفريغ موثوق"}
    return {"ok": False, "agree": False, "variants": normed,
            "ask": "أي صيغة أقرب للكلام؟ أو أعد التسجيل",
            "verdict": "المزودين مختلفين — محتاج تأكيد قبل المعالجة"}


def low_confidence_words(words, confidence) -> dict:
    """كاشف الكلمات ذات الثقة المنخفضة وسط تفريغ سليم (البند ١٤٥٤)."""
    rows = [str(w) for w in (words or []) if str(w).strip()]
    conf = [float(c) for c in (confidence or [])]
    if not rows or len(rows) != len(conf):
        return {"ok": False, "verdict": "محتاج كلمات وقيم ثقة بنفس العدد"}
    weak = [{"word": w, "confidence": round(c, 2)} for w, c in zip(rows, conf) if c < 0.7]
    if weak:
        return {"ok": False, "weak": weak,
                "verdict": f"{len(weak)} كلمة ثقتها منخفضة — تتأكد قبل الاعتماد"}
    return {"ok": True, "weak": [], "verdict": "كل الكلمات ثقتها كافية"}


def listen_repeat(attempts) -> dict:
    """اختبار السماع ثم التكرار (البند ١٤٥٩)."""
    rows = [a for a in (attempts or []) if a.get("correct") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش محاولات"}
    right = sum(1 for a in rows if a["correct"])
    score = round(100.0 * right / len(rows), 1)
    improved = bool(rows[-1]["correct"]) and not bool(rows[0]["correct"])
    return {"ok": score >= 70.0, "score": score, "attempts": len(rows),
            "improved": improved,
            "verdict": f"نجاح {score}% من {len(rows)} محاولة" + (" — في تحسن" if improved else "")}


def audio_quality_gate(meta: dict) -> dict:
    """مراجع جودة الصوت قبل الإرسال (البند ١٤٦٤)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات تسجيل"}
    problems = []
    if float(meta.get("seconds", 0)) < MIN_AUDIO_SEC:
        problems.append("قصير جدًا")
    if float(meta.get("noise", 0)) > MAX_NOISE:
        problems.append("ضجيج عالي")
    if float(meta.get("clipping", 0)) > 0.1:
        problems.append("الصوت مقطوع (clipping)")
    if problems:
        return {"ok": False, "send": False, "problems": problems,
                "verdict": "ما تتبعتش: " + "، ".join(problems)}
    return {"ok": True, "send": True, "verdict": "جودة الصوت مناسبة للتحليل"}


def continuity_check(chunks) -> dict:
    """مراجع استمرارية الصوت: فقدان أجزاء بسبب انقطاع الالتقاط (البند ١٤٦٧)."""
    rows = [c for c in (chunks or []) if c.get("start") is not None and c.get("end") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش مقاطع صوت"}
    rows.sort(key=lambda c: float(c["start"]))
    gaps = []
    for prev, nxt in zip(rows, rows[1:]):
        gap = round(float(nxt["start"]) - float(prev["end"]), 2)
        if gap > 0.05:
            gaps.append({"after": prev.get("id"), "gap": gap})
    if gaps:
        return {"ok": False, "gaps": gaps,
                "verdict": f"{len(gaps)} فجوة في التسجيل — ممكن يكون ضاع كلام"}
    return {"ok": True, "gaps": [], "verdict": "التسجيل متصل بلا فجوات"}


def describe_chart_aloud(description: str, elements) -> dict:
    """مدرب الوصف الصوتي للرسم أو المخطط (البند ١٤٧٦)."""
    said = _norm(description)
    rows = [str(e) for e in (elements or []) if str(e).strip()]
    if not said:
        return {"ok": False, "verdict": "مفيش وصف"}
    if not rows:
        return {"ok": False, "verdict": "مفيش عناصر مطلوب وصفها"}
    missing = [e for e in rows if _norm(e) not in said]
    return {"ok": not missing, "missing": missing,
            "verdict": (f"الوصف غطى {len(rows)} عنصر" if not missing
                        else "ناقص في الوصف: " + "، ".join(missing))}


def causal_explanation(effect: str, causes) -> dict:
    """مراجع الشرح السببي: النتيجة بأسبابها (البند ١٤٧٨)."""
    rows = [str(c) for c in (causes or []) if str(c).strip()]
    if not str(effect or "").strip():
        return {"ok": False, "verdict": "مفيش نتيجة محددة"}
    if not rows:
        return {"ok": False, "verdict": "مفيش أسباب مذكورة — ده ذكر نتيجة بس"}
    return {"ok": True, "effect": effect, "causes": rows,
            "verdict": f"النتيجة مع {len(rows)} سبب"}


def example_fit(definition: str, example: str, matches: bool) -> dict:
    """مراجع التعريف بالمثال (البند ١٤٨٠)."""
    if not str(definition or "").strip() or not str(example or "").strip():
        return {"ok": False, "verdict": "محتاج التعريف والمثال"}
    if not matches:
        return {"ok": False, "verdict": "المثال مش بيوضح التعريف — غيّره"}
    return {"ok": True, "verdict": "المثال بيوضح التعريف"}


def self_correction(spoken: str) -> dict:
    """مدرب تصحيح الإجابة ذاتيًا (البند ١٤٨٢)."""
    body = str(spoken or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش كلام"}
    markers = ("أقصد", "يعني", "لا،", "غلط", "أعيد", "قصدي")
    found = [m for m in markers if m in body]
    if found:
        return {"ok": True, "corrected": True, "markers": found,
                "verdict": "في تصحيح ذاتي في الكلام: " + "، ".join(found)}
    return {"ok": True, "corrected": False,
            "verdict": "مفيش تصحيح ذاتي — راجع إجابتك قبل ما تسلّم"}


def read_question_first(stem: str, answer: str, demand) -> dict:
    """مدرب قراءة السؤال قبل الإجابة (البند ١٤٨٤)."""
    body = _norm(answer)
    want = [str(d) for d in (demand or []) if str(d).strip()]
    if not str(stem or "").strip():
        return {"ok": False, "verdict": "مفيش سؤال"}
    if not body:
        return {"ok": False, "verdict": "مفيش إجابة"}
    if not want:
        return {"ok": False, "verdict": "مفيش مطلوب محدد للمقارنة"}
    missing = [d for d in want if _norm(d) not in body]
    return {"ok": not missing, "missing": missing,
            "verdict": ("الإجابة بترد على المطلوب" if not missing
                        else "الإجابة مش بترد على: " + "، ".join(missing))}


def colloquial_explanation(term: str, spoken: str, keeps_term: bool = True) -> dict:
    """مراجع شرح المصطلح بالعامية مع الحفاظ على المصطلح (البند ١٤٨٥)."""
    t = str(term or "").strip()
    if not t:
        return {"ok": False, "verdict": "مفيش مصطلح"}
    if not str(spoken or "").strip():
        return {"ok": False, "verdict": "مفيش شرح"}
    if keeps_term and _norm(t) not in _norm(spoken):
        return {"ok": False, "verdict": f"الشرح بالعامية نسّى المصطلح «{t}» — لازم يفضل موجود"}
    return {"ok": True, "verdict": f"شرح {t} بالعامية مع الحفاظ على المصطلح"}


def speech_to_points(transcript: str, max_points: int = 5) -> dict:
    """مساعد تحويل الكلام إلى نقاط مراجعة (البند ١٤٨٦)."""
    body = str(transcript or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش كلام"}
    sentences = [s.strip() for s in re.split(r"[.؟؛\n]+", body) if s.strip()]
    if not sentences:
        return {"ok": False, "verdict": "مفيش جمل كاملة"}
    picked = sentences[: max(1, int(max_points))]
    return {"ok": True, "points": picked, "count": len(picked),
            "verdict": f"{len(picked)} نقطة مراجعة من الكلام"}


def explain_without_book(transcript: str, key_points) -> dict:
    """اختبار شرح الدرس دون كتاب (البند ١٤٨٨)."""
    said = _norm(transcript)
    points = [str(p) for p in (key_points or []) if str(p).strip()]
    if not said:
        return {"ok": False, "verdict": "مفيش شرح"}
    if not points:
        return {"ok": False, "verdict": "مفيش نقاط مرجعية"}
    missing = [p for p in points if _norm(p) not in said]
    return {"ok": not missing, "missing": missing,
            "verdict": (f"شرحك غطى {len(points)} نقطة من غير كتاب" if not missing
                        else "ناقص: " + "، ".join(missing))}


def term_clarity(term: str, bank) -> dict:
    """مراجع وضوح المصطلح قبل شرحه (البند ١٤٩٢)."""
    key = _norm(term)
    if not key:
        return {"ok": False, "verdict": "مفيش مصطلح"}
    for row in bank or []:
        if _norm(row.get("term", "")) == key:
            return {"ok": True, "term": row["term"],
                    "definition": row.get("definition", ""),
                    "verdict": f"المصطلح «{row['term']}» معروف — ينفع يتشرح"}
    return {"ok": False, "blocked": True,
            "verdict": f"«{term}» مش مصطلح مخزون — ما تبنيش شرح عليه قبل ما تتأكد"}


def improvement_after_feedback(before: float, after: float) -> dict:
    """مراجع التحسن بعد التوجيه (البند ١٤٩٤)."""
    b, a = float(before), float(after)
    if not (0 <= b <= 1 and 0 <= a <= 1):
        return {"ok": False, "verdict": "الدرجات لازم تكون بين ٠ و١"}
    diff = round(a - b, 2)
    verdict = "تحسن" if diff > 0.05 else ("تراجع" if diff < -0.05 else "مفيش تغير")
    return {"ok": True, "diff": diff, "verdict": f"بعد التوجيه: {verdict} ({diff:+.0%})"}


def assessment_quality(meta: dict) -> dict:
    """محكمة جودة التقييم الصوتي (البند ١٤٩٥)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات تقييم"}
    reasons = []
    if float(meta.get("seconds", 0)) < 2.0:
        reasons.append("التسجيل قصير")
    if float(meta.get("transcript_confidence", 1)) < 0.7:
        reasons.append("ثقة التفريغ منخفضة")
    if float(meta.get("noise", 0)) > MAX_NOISE:
        reasons.append("ضجيج عالي")
    if reasons:
        return {"ok": False, "issue_assessment": False, "reasons": reasons,
                "verdict": "ما ينفعش أصدر حكم نطق: " + "، ".join(reasons)}
    return {"ok": True, "issue_assessment": True,
            "verdict": "التقييم الصوتي موثوق — ينفع الحكم"}
