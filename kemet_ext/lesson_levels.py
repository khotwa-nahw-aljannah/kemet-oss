"""مستويات الشرح الثلاثة: درس بتأسيس وتطبيق وامتحان، استنتاج المستوى من طول السؤال ومن نوع
الخطأ، قاعدة بتشبيه وتشريح واستثناءات، تخفيض المستوى عند تكرار السؤال، مسألة بفكرة وخطوات
واختصار، وأدب بمعنى وجماليات وصياغة، وعقيدة بأصل ومقارنة وشبهة، وحديث بمعنى ومفردات وأحكام،
ونحو بقاعدة وتطبيق وإعراب، وفقه بحكم ودليل وتفريع، ومعايرة المستوى لكل باب، وتصنيف صياغة
السؤال بين محدد ومفتوح.

بنود دفعة ١٣ جيميناي (high): ١٥٦٣–١٥٨٥.
"""
from __future__ import annotations

import re

LEVELS = ("تأسيسي", "تطبيقي", "امتحاني")

ADVANCED_MARKERS = (
    "استثناء", "قيد", "شاذ", "حالة خاصة", "تفصيل", "دقيق", "الفرق", "شبهة",
    "تعليل", "دليل", "تفريع", "ضابط", "إعراب", "علة",
)

ERROR_LEVELS = {"أصل المفهوم": "تأسيسي", "تطبيق": "تطبيقي", "صياغة": "امتحاني"}

OPEN_MARKERS = ("اشرح الدرس", "الدرس كله", "تكلم عن", "احكي لي عن", "كل حاجة عن", "اشرح لي")

MODES = ("فكرة", "خطوات", "اختصار")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _words(text: str) -> int:
    return len([w for w in str(text or "").split() if w.strip()])


def lesson_levels(topic: str, levels: dict) -> dict:
    """١٥٦٣: نفس الدرس بثلاثة مستويات، مع إمكانية التبديل بينها."""
    if not str(topic or "").strip():
        return {"ok": False, "reason": "لا درس بلا موضوع"}
    clean = {}
    for name in LEVELS:
        value = str((levels or {}).get(name, "")).strip()
        if not value:
            return {"ok": False, "reason": "مستوى ناقص", "missing": name}
        clean[name] = value
    return {"ok": True, "topic": str(topic).strip(), "levels": clean,
            "order": list(LEVELS), "default": LEVELS[0], "switchable": True}


def pick_level(lesson: dict, student_level: str) -> dict:
    """١٥٦٣: المستوى الأنسب يُعرض أولًا، والتبديل متاح بأمر واحد."""
    if not isinstance(lesson, dict) or not lesson.get("levels"):
        return {"ok": False, "reason": "لا مستويات في هذا الدرس"}
    want = str(student_level or "").strip() or LEVELS[0]
    if want not in LEVELS:
        return {"ok": False, "reason": "مستوى غير معروف", "level": want}
    return {"ok": True, "first": want, "text": lesson["levels"][want],
            "others": [lv for lv in LEVELS if lv != want]}


def detect_level_from_question(question: str) -> dict:
    """١٥٦٤: طول السؤال ومصطلحاته يضبطان عمق الشرح تلقائيًا."""
    q = str(question or "").strip()
    if not q:
        return {"ok": False, "reason": "لا سؤال بلا نص"}
    n = _words(q)
    advanced = [m for m in ADVANCED_MARKERS if _norm(m) in _norm(q)]
    if advanced or n > 18:
        level = "امتحاني"
    elif n <= 6:
        level = "تأسيسي"
    else:
        level = "تطبيقي"
    return {"ok": True, "level": level, "words": n, "advanced": advanced}


def detect_level_from_error(error_kind: str) -> dict:
    """١٥٦٥: نوع الخطأ يحدد المستوى، فلا يُعاد الدرس كاملًا."""
    kind = str(error_kind or "").strip()
    if not kind:
        return {"ok": False, "reason": "لا خطأ بلا نوع"}
    level = ERROR_LEVELS.get(kind)
    if not level:
        return {"ok": False, "reason": "نوع خطأ غير معروف", "kind": kind}
    focus = {"أصل المفهوم": "إعادة بناء الفكرة الأساسية بمثال واحد",
             "تطبيق": "حل مثالين على الخطوة نفسها",
             "صياغة": "ضبط صياغة الجواب لا شرح الدرس"}[kind]
    return {"ok": True, "error_kind": kind, "level": level, "focus": focus,
            "repeat_whole_lesson": False}


def rule_levels(rule: str, analogy: str, breakdown: str, exceptions: str) -> dict:
    """١٥٦٦: القاعدة بتشبيه، ثم تشريح عناصرها، ثم استثناءاتها."""
    if not str(rule or "").strip():
        return {"ok": False, "reason": "لا قاعدة بلا نص"}
    parts = {"تشبيه": str(analogy or "").strip(), "تشريح": str(breakdown or "").strip(),
             "استثناءات": str(exceptions or "").strip()}
    missing = [k for k, v in parts.items() if not v]
    if missing:
        return {"ok": False, "reason": "مستوى ناقص", "missing": missing}
    return {"ok": True, "rule": str(rule).strip(), "levels": parts,
            "order": ["تشبيه", "تشريح", "استثناءات"]}


def downgrade_on_repeat(level: str, repeat_count: int, new_phrasing: str,
                        previous_phrasings: list = None) -> dict:
    """١٥٦٨: تكرار السؤال يخفض المستوى ويغيّر العبارة، لا يكرّرها."""
    lv = str(level or "").strip()
    if lv not in LEVELS:
        return {"ok": False, "reason": "مستوى غير معروف", "level": lv}
    if not str(new_phrasing or "").strip():
        return {"ok": False, "reason": "لا صياغة بديلة"}
    prev = [_norm(p) for p in (previous_phrasings or []) if str(p).strip()]
    if _norm(new_phrasing) in prev:
        return {"ok": False, "reason": "الصياغة الجديدة تكرر عبارة سابقة"}
    try:
        count = int(repeat_count)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد التكرار غير صالح"}
    if count < 2:
        return {"ok": True, "level": lv, "downgraded": False}
    idx = LEVELS.index(lv)
    new_level = LEVELS[max(0, idx - 1)]
    return {"ok": True, "level": new_level, "downgraded": new_level != lv,
            "phrasing": str(new_phrasing).strip(), "concrete_example_required": True}


def problem_levels(mode: str, idea: str = "", steps: str = "", quick: str = "") -> dict:
    """١٥٦٩: فكرة الحل أو الخطوات كاملة أو حل مختصر للمراجعة."""
    m = str(mode or "").strip()
    if m not in MODES:
        return {"ok": False, "reason": "مستوى مسألة غير معروف", "mode": m}
    body = {"فكرة": idea, "خطوات": steps, "اختصار": quick}[m]
    if not str(body or "").strip():
        return {"ok": False, "reason": "مستوى المسألة فارغ", "mode": m}
    return {"ok": True, "mode": m, "text": str(body).strip(),
            "with_reasoning": m == "خطوات"}


def literature_levels(text: str, meaning: str, imagery: str, exam_answer: str) -> dict:
    """١٥٧١: معنى النص، ثم جمالياته، ثم ترتيب إجابة الامتحان."""
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا نص أدبي بلا مقطع"}
    parts = {"معنى": str(meaning or "").strip(), "جماليات": str(imagery or "").strip(),
             "صياغة": str(exam_answer or "").strip()}
    missing = [k for k, v in parts.items() if not v]
    if missing:
        return {"ok": False, "reason": "مستوى ناقص", "missing": missing}
    return {"ok": True, "text": str(text).strip(), "levels": parts}


def aqeedah_levels(principle: str, differences: str, doubts: str) -> dict:
    """١٥٧٣: الأصل، ثم الفروق والقيود، ثم الإشكالات المقررة وحلها."""
    if not str(principle or "").strip():
        return {"ok": False, "reason": "لا أصل بلا نص"}
    parts = {"أصل": str(principle).strip(), "مقارنة": str(differences or "").strip(),
             "شبهة": str(doubts or "").strip()}
    missing = [k for k, v in parts.items() if not v]
    if missing:
        return {"ok": False, "reason": "مستوى ناقص", "missing": missing}
    return {"ok": True, "levels": parts}


def hadith_levels(overall: str, words: str, rulings: str) -> dict:
    """١٥٧٥: المعنى الإجمالي، ثم المفردات، ثم الأحكام والفوائد."""
    if not str(overall or "").strip():
        return {"ok": False, "reason": "لا حديث بلا معنى إجمالي"}
    parts = {"معنى": str(overall).strip(), "مفردات": str(words or "").strip(),
             "أحكام": str(rulings or "").strip()}
    missing = [k for k, v in parts.items() if not v]
    if missing:
        return {"ok": False, "reason": "مستوى ناقص", "missing": missing}
    return {"ok": True, "levels": parts}


def grammar_levels(rule: str, examples: str, irab: str) -> dict:
    """١٥٧٧: القاعدة، ثم التطبيق على أمثلة، ثم ضبط الإعراب."""
    if not str(rule or "").strip():
        return {"ok": False, "reason": "لا قاعدة بلا نص"}
    parts = {"قاعدة": str(rule).strip(), "تطبيق": str(examples or "").strip(),
             "إعراب": str(irab or "").strip()}
    missing = [k for k, v in parts.items() if not v]
    if missing:
        return {"ok": False, "reason": "مستوى ناقص", "missing": missing}
    return {"ok": True, "levels": parts}


def fiqh_levels(hukm: str, dalil: str, furu: str) -> dict:
    """١٥٨٠: الحكم، ثم الدليل أو العلة، ثم الفروع والحالات."""
    if not str(hukm or "").strip():
        return {"ok": False, "reason": "لا مسألة بلا حكم"}
    parts = {"حكم": str(hukm).strip(), "دليل": str(dalil or "").strip(),
             "تفريع": str(furu or "").strip()}
    missing = [k for k, v in parts.items() if not v]
    if missing:
        return {"ok": False, "reason": "مستوى ناقص", "missing": missing}
    return {"ok": True, "levels": parts}


def calibrate_level(mastery: dict, new_topic: str, previous_topic: str) -> dict:
    """١٥٨١: المستوى يُقاس لكل باب، فالطالب المتقن لباب يبدأ الباب الجديد بتمهيد."""
    if not str(new_topic or "").strip():
        return {"ok": False, "reason": "لا باب جديد بلا اسم"}
    m = mastery if isinstance(mastery, dict) else {}
    prev = str(previous_topic or "").strip()
    prev_level = str(m.get(prev, "")).strip() if prev else ""
    if prev_level and prev_level not in LEVELS:
        return {"ok": False, "reason": "مستوى سابق غير معروف", "level": prev_level}
    new_level = str(m.get(str(new_topic).strip(), "")).strip()
    if new_level and new_level not in LEVELS:
        return {"ok": False, "reason": "مستوى الباب الجديد غير معروف", "level": new_level}
    start = new_level or LEVELS[0]
    return {"ok": True, "topic": str(new_topic).strip(), "start_level": start,
            "previous_level": prev_level or None,
            "carry_over": False, "raise_after_response": True}


def classify_question_shape(question: str) -> dict:
    """١٥٨٥: سؤال محدد ⇐ إجابة مركزة، وسؤال مفتوح ⇐ خريطة مختصرة."""
    q = str(question or "").strip()
    if not q:
        return {"ok": False, "reason": "لا سؤال بلا نص"}
    open_hit = any(_norm(m) in _norm(q) for m in OPEN_MARKERS)
    shape = "مفتوح" if (open_hit or _words(q) > 14) else "محدد"
    answer = "خريطة منظمة مختصرة" if shape == "مفتوح" else "إجابة مركزة على النقطة"
    return {"ok": True, "shape": shape, "answer_shape": answer}
