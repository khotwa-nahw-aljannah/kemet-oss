"""تصنيف الطلب وتوجيهه: القواعد بتحسم الحالات الواضحة، والموديل للحالات الغامضة.

ده مسار سريع: أغلب اللي بيوصل لكيميت هو ٦-٧ أنواع طلبات. تصنيفهم بقواعد
ثابتة أسرع وأرخص وأقدر أختبره من أي موديل، والغموض بيروح للموديل صريح.
"""
from __future__ import annotations

from dataclasses import dataclass

RULES: dict[str, tuple[str, ...]] = {
    "reminder": ("فكرني", "افتكرني", "ذكرني", "كل يوم", "كل أسبوع", "بكرة"),
    "task": ("مهمة", "مهام", "ورايا", "شغل", "لازم أعمل", "اعمل مهمة", "اعملي مهمة",
             "ضيف مهمة", "ضيفلي مهمة", "سجل مهمة", "تاسك"),
    "design": ("تصميم", "بوستر", "ستوري", "ثمبنيل", "بانر", "غلاف", "صمم"),
    "code": ("كود", "دالة", "برمجة", "بايثون", "python", "خطأ", "error", "درس"),
    "study": ("ذاكر", "مذاكرة", "امتحان", "منهج", "درس", "مراجعة", "جدول"),
    "search": ("ابحث", "دور", "هات لي", "مصدر", "معلومة", "أسعار", "سعر"),
    "transcribe": ("فويس", "رسالة صوتية", "سجلت", "تسجيل", "صوت"),
    "status": ("إيه اللي ورايا", "ايه اللي ورايا", "مهامي", "قائمة"),
    "math": ("احسب", "كم يساوي", "×", "÷", "=", "+", "^"),
    "irab": ("إعراب", "اعراب", "أعرب", "اعرب"),
    "recite": ("تسميع", "أسمع", "اسمع", "حفظ"),
    "book": ("الكتاب", "كتبي", "الملف", "دوّر في", "دور في"),
}

CAPABILITY = {
    "reminder": "tasks",
    "task": "tasks",
    "design": "design",
    "code": "tutor",
    "study": "tutor",
    "search": "live_web",
    "transcribe": "voice",
    "status": "tasks",
    "math": "math",
    "irab": "irab",
    "recite": "memorize",
    "book": "book",
    "chat": "chat",
}

CONFIDENT = 0.5


@dataclass(frozen=True)
class Intent:
    name: str
    confidence: float
    capability: str
    needs_model: bool

    @property
    def certain(self) -> bool:
        return not self.needs_model


def _score(text: str, words: tuple[str, ...]) -> int:
    low = (text or "").lower()
    return sum(1 for word in words if word.lower() in low)


def classify(text: str) -> Intent:
    body = (text or "").strip()
    if not body:
        return Intent("chat", 0.0, "chat", True)
    scores = {name: _score(body, words) for name, words in RULES.items()}
    best = max(scores, key=lambda name: scores[name])
    hits = scores[best]
    if hits == 0:
        return Intent("chat", 0.0, "chat", True)
    total = sum(scores.values()) or 1
    confidence = round(min(0.95, 0.4 + 0.3 * hits) * (hits / total), 2)
    if confidence < CONFIDENT:
        return Intent(best, confidence, "chat", True)
    return Intent(best, confidence, CAPABILITY[best], False)


def route(text: str) -> dict:
    """اللي المسار السريع بيرجّعه للمنسّق."""
    intent = classify(text)
    return {
        "intent": intent.name,
        "capability": intent.capability,
        "confidence": intent.confidence,
        "needs_model": intent.needs_model,
    }


def explain(text: str) -> str:
    intent = classify(text)
    if intent.needs_model:
        return f"الطلب غامض ({intent.name}, ثقة {intent.confidence}) — رايح للموديل."
    return f"اتصنّف: {intent.name} → {intent.capability} (ثقة {intent.confidence})."
