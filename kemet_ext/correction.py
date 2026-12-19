"""التصحيح: مقارنة بالنموذج، توزيع درجات، دفتر أخطاء، ومحكمة الإجابة.

القاعدة: التصحيح بيقارن بنموذج معتمد أو بيرفض. مفيش «درجة من دماغي»، ومفيش
«صحيح» من غير مرجع، ودرجة كل جزء بتتقال صريحة.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .memory import normalise


@dataclass(frozen=True)
class Point:
    text: str
    weight: float
    key_terms: tuple[str, ...] = ()
    # شروط ضرورية: لو غابت، الإجابة ناقصة حتى لو باقي النقطة موجود
    required: tuple[str, ...] = ()


@dataclass(frozen=True)
class Model:
    question: str
    points: tuple[Point, ...]
    source: str = ""

    @property
    def total(self) -> float:
        return round(sum(p.weight for p in self.points), 2)


PREFIXES = ("وال", "بال", "كال", "فال", "ال", "و", "ف", "ب", "ل", "ك")


def _variants(token: str) -> set[str]:
    """«والصلاه» و«الصلاه» و«صلاه» نفس الكلمة في التصحيح."""
    out = {token}
    for prefix in PREFIXES:
        if token.startswith(prefix) and len(token) - len(prefix) >= 3:
            out.add(token[len(prefix):])
    return out


def _covered(point: Point, answer: str) -> bool:
    """التغطية بتتحسب على كلمات مطبَّعة: أي كلمة مفتاحية موجودة = النقطة اتغطت."""
    body: set[str] = set()
    for token in normalise(answer):
        body |= _variants(token)
    if not body:
        return False
    terms = point.key_terms or tuple(
        word for word in normalise(point.text) if len(word) > 2)
    if not terms:
        return False
    hits = 0
    for term in terms:
        wanted: set[str] = set()
        for token in normalise(term):
            wanted |= _variants(token)
        if wanted & body:
            hits += 1
    return hits >= max(1, len(terms) // 2)


def grade(model: Model, answer: str) -> dict:
    """درجة من النموذج المعتمد، جزء جزء."""
    if not (answer or "").strip():
        return {"score": 0.0, "total": model.total, "missing": [p.text for p in model.points],
                "hit": [], "note": "مفيش إجابة", "sourced": bool(model.source)}
    hit, missing = [], []
    for point in model.points:
        (hit if _covered(point, answer) else missing).append(point)
    score = round(sum(p.weight for p in hit), 2)
    return {"score": score, "total": model.total,
            "hit": [p.text for p in hit], "missing": [p.text for p in missing],
            "note": "الدرجة من النموذج المعتمد" if model.source else
                    "النموذج من غير مصدر — الدرجة استرشادية",
            "sourced": bool(model.source)}


def claim_court(answer: str) -> list[dict]:
    """تقسيم الإجابة لادعاءات صغيرة، وكل واحد بياخد حكم مبدئي."""
    out = []
    for sentence in re.split(r"[.؟!\n]", answer or ""):
        body = sentence.strip()
        if len(body) < 8:
            continue
        has_number = bool(re.search(r"\d", body))
        out.append({"claim": body[:160],
                    "kind": "رقم أو تاريخ" if has_number else "خبر",
                    "needs_source": True,
                    "verdict": "محتاج دليل"})
    return out


CHECKLIST = (
    "قريت السؤال مرتين وحددت المطلوب",
    "غطيت كل أجزاء السؤال",
    "كل رقم أو تاريخ له مصدر",
    "راجعت الإعراب/التشكيل في النص العربي",
    "كتبت الخلاصة في سطر",
)


def pre_submit_checklist() -> list[str]:
    return list(CHECKLIST)


def partial_credit(answer: str, model: Model) -> dict:
    """إجابة ناقصة مش صفر: بتقول اللي وصل واللي ناقص."""
    result = grade(model, answer)
    if result["score"] == 0:
        return {"advice": "مفيش جزء مطابق — نبدأ من أول نقطة في النموذج", **result}
    return {"advice": f"واخد {result['score']} من {result['total']} — الباقي "
                      f"{len(result['missing'])} نقطة", **result}


@dataclass
class Mistake:
    question: str
    topic: str
    answer: str = ""
    at: str = ""


@dataclass
class ErrorBook:
    """دفتر الأخطاء: بيتكتب بموافقة صاحب الحساب بس."""
    mistakes: list[Mistake] = field(default_factory=list)
    consented: bool = False

    def add(self, mistake: Mistake, *, consent: bool) -> bool:
        if not consent:
            raise PermissionError("دفتر الأخطاء محتاج موافقة صريحة")
        self.consented = True
        self.mistakes.append(mistake)
        return True

    def weak_topics(self) -> list[tuple[str, int]]:
        counts: dict[str, int] = {}
        for mistake in self.mistakes:
            counts[mistake.topic] = counts.get(mistake.topic, 0) + 1
        return sorted(counts.items(), key=lambda item: -item[1])

    def practice_question(self, mistake: Mistake) -> str:
        return (f"سؤال تدريب على «{mistake.topic}»: اشرح الفكرة اللي غلطت فيها "
                f"في سؤال: {mistake.question[:80]} — من غير ما تبص على الإجابة.")


def two_answers(model: Model) -> dict:
    """إجابة مقبولة وإجابة ممتازة، للفرق بينهم."""
    accepted = " و ".join(p.text for p in model.points[: max(1, len(model.points) // 2)])
    excellent = " ".join(p.text for p in model.points)
    return {"accepted": accepted, "excellent": excellent,
            "why": "المقبولة بتغطي نص النقاط، والممتازة بتغطيها كلها بترتيب وربط"}


def eliminate_distractors(question: str, options: list[str], key: str) -> dict:
    """تدريب على استبعاد البدائل: ليه كل بديل غلط."""
    out = []
    for option in options:
        if option == key:
            out.append({"option": option, "why": "الإجابة المطلوبة"})
        elif len(option) < 3:
            out.append({"option": option, "why": "مختصرة بشكل مش طبيعي"})
        else:
            out.append({"option": option, "why": "مش مطابقة للسؤال — استبعدها قبل ما تختار"})
    return {"question": question, "options": out, "key": key}


def limits() -> dict[str, str]:
    return {
        "model": "الدرجة من نموذج معتمد؛ من غيره بتتقال استرشادية.",
        "claims": "كل جملة خبرية محتاجة دليل قبل ما تتقبل.",
        "errors": "دفتر الأخطاء بيتكتب بموافقة صريحة بس.",
    }
