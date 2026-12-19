"""التصحيح والدرجات: خصم عادل، إثبات لكل خصم، واستئناف آمن.

القواعد اللي الملف ده بيحميها:
- خطأ أصلي واحد بيتخصم مرة واحدة، مش مرة لكل خطوة امتدّت منه.
- إجابة صح بصياغة تانية مش بتتخصم.
- «النتيجة صح والطريق غلط» مش زي «الطريق صح والحساب غلط في الآخر».
- كل خصم معاه اقتباس من إجابة الطالب ومرجع من المنهج ونسخة المنهج نفسها.
- التصحيح بيتستأنف من المرحلة اللي وقفت، ومحاولة واحدة بتطلع نتيجة واحدة.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
from dataclasses import dataclass, field

from . import correction
from .memory import normalise

RIGHT = "صح"
RIGHT_PATH_WRONG = "النتيجة صح والطريق ناقص"
PATH_RIGHT_SLIP = "الخطوات صح وخطأ حسابي في الآخر"
WRONG = "غلط"
RESTATED = "صح بصياغة تانية"
PARTIAL = "إجابة ناقصة — فيه اللي وصل وفيه اللي ناقص"

NUM_RE = re.compile(r"-?\d+(?:[.,]\d+)?")


# ---------------------------------------------------------------- نسخة المنهج
@dataclass(frozen=True)
class CurriculumRef:
    """إثبات إن التصحيح على نسخة المنهج الصح."""

    name: str
    version: str
    checksum: str = ""

    @property
    def proven(self) -> bool:
        return bool(self.name and self.version and len(self.version) >= 3)

    def as_line(self) -> str:
        base = f"{self.name} — نسخة {self.version}"
        return base + (f" (بصمة {self.checksum[:12]})" if self.checksum else "")


# ---------------------------------------------------------------- ١) تكرار العقوبة
@dataclass(frozen=True)
class Miss:
    """نقطة ناقصة في إجابة الطالب، وسببها الأصلي."""

    text: str
    weight: float
    root: str = ""          # معرّف الخطأ الأصلي؛ الفاضي = سبب مستقل
    quote: str = ""         # اقتباس من إجابة الطالب


@dataclass
class Deduction:
    root: str
    weight: float
    points: list[str] = field(default_factory=list)
    quote: str = ""
    reference: str = ""
    curriculum: str = ""
    cascaded: bool = False      # امتداد لخطأ اتخصم قبل كده

    @property
    def counted(self) -> bool:
        return not self.cascaded

    def line(self) -> str:
        head = f"−{self.weight:g}" if self.counted else "مش متخصوم (امتداد لنفس الخطأ)"
        parts = [head, "، ".join(self.points)]
        if self.quote:
            parts.append(f"اقتباس: «{self.quote}»")
        if self.reference:
            parts.append(f"المرجع: {self.reference}")
        if self.curriculum:
            parts.append(self.curriculum)
        return " — ".join(parts)


def deduct(misses: list[Miss], *, reference: str = "",
           curriculum: CurriculumRef | None = None) -> list[Deduction]:
    """خصم واحد لكل خطأ أصلي، وكل خصم معاه إثباته."""
    if curriculum is not None and not curriculum.proven:
        raise ValueError("مفيش إثبات لنسخة المنهج — مش هخصم من غير مرجع")
    seen: dict[str, Deduction] = {}
    out: list[Deduction] = []
    for miss in misses:
        root = (miss.root or "").strip()
        if root and root in seen:
            first = seen[root]
            first.cascaded = False
            out.append(Deduction(root=root, weight=0.0, points=[miss.text],
                                 quote=miss.quote, reference=reference,
                                 curriculum=curriculum.as_line() if curriculum else "",
                                 cascaded=True))
            continue
        item = Deduction(root=root or f"miss-{len(out)}", weight=miss.weight,
                         points=[miss.text], quote=miss.quote, reference=reference,
                         curriculum=curriculum.as_line() if curriculum else "")
        out.append(item)
        if root:
            seen[root] = item
    return out


def total_deduction(items: list[Deduction]) -> float:
    return round(sum(item.weight for item in items if item.counted), 2)


# ---------------------------------------------------------------- ٢) المعنى
SYNONYMS = {
    "مرفوع": ("مبتدأ", "فاعل", "خبر"),
    "منصوب": ("مفعول", "حال", "خبر"),
    "مجزوم": ("جزم",),
}

FILLER = ("بس", "كده", "يعني", "تمام", "فقط", "اللي هو")


def _tokens(text: str) -> list[str]:
    """كلمات مطبَّعة، وبكل صيغة ممكنة للبادئة (والمفعول = المفعول)."""
    out: set[str] = set()
    for word in normalise(text):
        if word in FILLER:
            continue
        out |= correction._variants(word)
    return sorted(out)


def _numbers(text: str) -> list[float]:
    out = []
    for raw in NUM_RE.findall(" ".join(normalise(text))):
        try:
            out.append(float(raw.replace(",", ".")))
        except ValueError:
            continue
    return out


def same_meaning(answer: str, expected: str) -> bool:
    """نفس المعنى: نفس الأرقام ونفس الكلمات الجوهرية (بصياغة أو ترتيب مختلف)."""
    left, right = _tokens(answer), _tokens(expected)
    if not left or not right:
        return False
    left_numbers, right_numbers = _numbers(answer), _numbers(expected)
    if left_numbers or right_numbers:
        if sorted(left_numbers) != sorted(right_numbers):
            return False
    left_set, right_set = set(left), set(right)
    # النفي مش صياغة تانية: «غير مرفوع» مش «مرفوع»
    if bool(left_set & set(NEGATIONS)) != bool(right_set & set(NEGATIONS)):
        return False
    if left_set == right_set:
        return True
    # المهم: كل كلمة جوهرية في المتوقع موجودة أو ليها مرادف في الإجابة
    missing = []
    for word in right_set:
        if word in left_set:
            continue
        alternatives = SYNONYMS.get(word, ())
        if any(alt in left_set for alt in alternatives):
            continue
        missing.append(word)
    return len(missing) <= max(0, len(right_set) // 5)


# ---------------------------------------------------------------- ٣) نوع الحكم
def classify(*, expected: str, answer: str, steps: list[str],
             expected_steps: list[str] | None = None) -> str:
    """يفرّق بين «النتيجة صح والطريق ناقص» و«الطريق صح والغلط في الآخر»."""
    if same_meaning(answer, expected):
        if not expected_steps or len([s for s in steps if s.strip()]) >= len(expected_steps):
            return RIGHT
        return RIGHT_PATH_WRONG
    # النتيجة غلط: هل الطريق كامل؟ (الغلط في الآخر بس)
    filled = [step for step in steps if step.strip()]
    if filled and _numbers(answer) and _numbers(expected):
        if expected_steps and len(filled) >= len(expected_steps):
            return PATH_RIGHT_SLIP
        if not expected_steps:
            return PATH_RIGHT_SLIP
    if expected_steps and same_meaning(" ".join(filled), " ".join(expected_steps)):
        return PATH_RIGHT_SLIP
    return WRONG


# ---------------------------------------------------------------- ٥) الاستئناف
STAGES = ("received", "parsed", "graded", "delivered")


@dataclass
class Attempt:
    attempt_id: str
    question: str = ""
    answer: str = ""
    stage: str = "received"
    result: dict = field(default_factory=dict)
    failed_stage: str = ""
    error: str = ""

    @property
    def next_stage(self) -> str:
        index = STAGES.index(self.stage) if self.stage in STAGES else 0
        return STAGES[min(index + 1, len(STAGES) - 1)]


class AttemptStore:
    """حالة المحاولة محفوظة، فالانقطاع مش بيرجّع الطالب للسؤال تاني."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._items: dict[str, Attempt] = {}

    def save(self, attempt: Attempt) -> Attempt:
        with self._lock:
            self._items[attempt.attempt_id] = attempt
        return attempt

    def get(self, attempt_id: str) -> Attempt:
        with self._lock:
            if attempt_id not in self._items:
                raise KeyError(f"مفيش محاولة {attempt_id}")
            return self._items[attempt_id]

    def resume(self, attempt_id: str, *, expected: str, steps: list[str],
               expected_steps: list[str] | None = None) -> dict:
        """يستأنف من المرحلة اللي وقفت، مش من الأول."""
        attempt = self.get(attempt_id)
        if attempt.stage == "delivered":
            return attempt.result
        if attempt.stage == "received":
            attempt.answer = attempt.answer.strip()
            if not attempt.answer:
                attempt.error = "مفيش إجابة محفوظة"
                raise ValueError(attempt.error)
            attempt.stage = "parsed"
        if attempt.stage == "parsed":
            attempt.result = {"verdict": classify(expected=expected, answer=attempt.answer,
                                                  steps=steps, expected_steps=expected_steps)}
            attempt.stage = "graded"
        if attempt.stage == "graded":
            attempt.result.setdefault("answer", attempt.answer)
            attempt.stage = "delivered"
        self.save(attempt)
        return attempt.result


JSON_ANSWER_KEYS = ("answer", "final", "solution", "إجابة", "النتيجة", "text")


def repair_json(raw: str) -> dict:
    """JSON اتقطع أو اتلخبط: بنستخرج اللي فيه بدل ما نضيّع الإجابة."""
    text = (raw or "").strip()
    try:
        loaded = json.loads(text)
        if isinstance(loaded, dict):
            return loaded
    except json.JSONDecodeError:
        pass
    out: dict = {}
    for key in JSON_ANSWER_KEYS:
        match = re.search(rf'"{key}"\s*:\s*"((?:[^"\\]|\\.)*)', text)
        if match:
            try:
                out[key] = json.loads('"' + match.group(1) + '"')
            except json.JSONDecodeError:
                out[key] = match.group(1)
            break
    if not out:
        # مفيش مفتاح معروف: بناخد أطول نص بين علامتي تنصيص
        candidates = re.findall(r'"((?:[^"\\]|\\.){3,})"', text)
        if candidates:
            out["answer"] = max(candidates, key=len)
    if not out and text:
        out["answer"] = text
    out["repaired"] = True
    return out


def restore_after_cut(partial: str, full: str | None) -> dict:
    """انقطاع البث: بنرجّع النص الكامل لو وصل، وإلا الجزء مع علامة صريحة."""
    if (full or "").strip():
        return {"answer": full.strip(), "complete": True, "note": ""}
    body = (partial or "").strip()
    return {"answer": body, "complete": False,
            "note": "الرد اتقطع قبل الآخر — ده اللي وصل" if body else "مفيش نص وصل"}


# ---------------------------------------------------------------- ٦) نتيجة واحدة
class ResultGuard:
    """نتيجة تصحيح واحدة لكل محاولة — مفيش إرسال مكرر لنفس النتيجة."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._sent: dict[str, dict] = {}

    def deliver(self, attempt_id: str, result: dict) -> dict:
        with self._lock:
            if attempt_id in self._sent:
                return {**self._sent[attempt_id], "duplicate": True, "sent": False}
            self._sent[attempt_id] = dict(result)
            return {**result, "duplicate": False, "sent": True}

    def already_sent(self, attempt_id: str) -> bool:
        with self._lock:
            return attempt_id in self._sent


def fingerprint(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:12]


def grade_answer(model: correction.Model, answer: str, *,
                 steps: list[str] | None = None,
                 misses: list[Miss] | None = None,
                 curriculum: CurriculumRef | None = None) -> dict:
    """تصحيح كامل: درجة + حكم + خصومات مبرَّرة."""
    base = correction.grade(model, answer)
    expected = " ".join(point.text for point in model.points)
    verdict = classify(expected=expected, answer=answer, steps=list(steps or []),
                       expected_steps=[point.text for point in model.points])
    items = deduct(misses or [], reference=model.source, curriculum=curriculum)
    if verdict == WRONG and 0 < base["score"] < base["total"]:
        # جزء من النقاط وصل: ده «ناقص» مش «غلط»
        verdict = PARTIAL
    return {
        "verdict": verdict,
        "score": base["score"],
        "total": base["total"],
        "deductions": [item.line() for item in items],
        "deducted": total_deduction(items),
        "restated": verdict == RESTATED,
        "sourced": base["sourced"],
        "curriculum": curriculum.as_line() if curriculum else "",
    }


# ---------------------------------------------------------------- 751) ميزان الدرجة
@dataclass(frozen=True)
class Unit:
    """وحدة معرفية في نموذج الإجابة: وزنها، ومصطلحاتها، وشروطها الضرورية."""

    text: str
    weight: float
    terms: tuple[str, ...] = ()
    required: tuple[str, ...] = ()


def units_of(model: "correction.Model") -> list[Unit]:
    out = []
    for point in model.points:
        terms = point.key_terms or tuple(
            word for word in normalise(point.text) if len(word) > 2)
        out.append(Unit(text=point.text, weight=point.weight, terms=tuple(terms),
                        required=tuple(point.required)))
    return out


def _find_span(answer: str, terms: tuple[str, ...]) -> tuple[int, int]:
    """موقع أول مصطلح من الوحدة جوه إجابة الطالب (بداية، نهاية) أو (−1، −1)."""
    body = answer or ""
    low = body.lower()
    best = (-1, -1)
    for term in terms:
        for word in correction._variants(normalise(term)[0]) if normalise(term) else ():
            index = low.find(word)
            if index >= 0 and (best[0] < 0 or index < best[0]):
                best = (index, index + len(word))
                break
    return best


def balance(model: "correction.Model", answer: str) -> dict:
    """درجة مفصّلة: كل وحدة، وزنها، حالتها، وموقعها في نص الطالب."""
    rows = []
    accepted = 0.0
    for unit in units_of(model):
        point = correction.Point(unit.text, unit.weight, unit.terms)
        hit = correction._covered(point, answer)
        start, end = _find_span(answer, unit.terms)
        rows.append({"unit": unit.text, "weight": unit.weight,
                     "state": "مقبولة" if hit else "مرفوضة",
                     "span": [start, end],
                     "quote": (answer or "")[start:end] if start >= 0 else ""})
        if hit:
            accepted += unit.weight
    total = round(sum(row["weight"] for row in rows), 2)
    return {"rows": rows, "accepted": round(accepted, 2), "total": total,
            "line": f"{round(accepted, 2):g} من {total:g}"}


# ---------------------------------------------------------------- 755) الإجابة المركبة
def _all_terms_in(terms: tuple[str, ...], text: str) -> bool:
    """كل مصطلحات الوحدة موجودة — مش نصها (ده الفرق بين «فهمت» و«فهمت غلط»)."""
    body: set[str] = set()
    for token in normalise(text):
        body |= correction._variants(token)
    if not terms:
        return False
    for term in terms:
        wanted: set[str] = set()
        for token in normalise(term):
            wanted |= correction._variants(token)
        if not (wanted & body):
            return False
    return True


def claims_of(answer: str) -> list[str]:
    """تقسيم الإجابة لادعاءات مستقلة (جملة أو عبارة بعد فاصلة)."""
    parts = re.split(r"[.؟!\n؛;]|،\s*(?=[^\s]{3,})", answer or "")
    return [part.strip(" ،") for part in parts if len(part.strip(" ،")) >= 4]


def classify_claims(answer: str, model: "correction.Model") -> list[dict]:
    """كل ادعاء لوحده: صحيح / خاطئ / غير محسوم، ووزنه."""
    units = units_of(model)
    rows = []
    for claim in claims_of(answer):
        matched = [u for u in units if _all_terms_in(u.terms, claim)]
        if matched:
            state = "صحيح"
            weight = max(u.weight for u in matched)
        elif negation_flip(claim, " ".join(u.text for u in units)):
            state = "خاطئ"
            weight = 0.0
        elif any(_all_terms_in((u.terms[0],), claim) for u in units if u.terms):
            # الادعاء بيمس وحدة من نموذج الإجابة وبيناقض باقيها
            state = "خاطئ"
            weight = 0.0
        else:
            state = "غير محسوم"
            weight = 0.0
        rows.append({"claim": claim, "state": state, "weight": weight})
    return rows


# ---------------------------------------------------------------- 756) الشروط الضرورية
def missing_conditions(model: "correction.Model", answer: str) -> list[str]:
    """شروط ضرورية غايب ذكرها — بتغيّر الحكم حتى لو باقي الإجابة صح."""
    missing = []
    for unit in units_of(model):
        for condition in unit.required:
            words = tuple(w for w in normalise(condition) if len(w) > 2)
            if not _all_terms_in(words, answer):
                missing.append(f"{unit.text}: {condition}")
    return missing


# ---------------------------------------------------------------- 757) الحشو
def padding(answer: str, model: "correction.Model") -> dict:
    """كلام زيادة مش بيضيف وحدة معرفية: مش بياخد درجة، ومش بيتخصم منه."""
    units = units_of(model)
    known: set[str] = set()
    for unit in units:
        for term in unit.terms:
            for token in normalise(term):
                known |= correction._variants(token)
    tokens = normalise(answer)
    extra = [token for token in tokens
             if token not in known and token not in FILLER
             and not any(token in correction._variants(k) for k in known)]
    words = max(1, len(tokens))
    extra_words = len(extra)
    return {"padding_claims": extra, "ratio": round(extra_words / words, 2),
            "note": "الحشو مش بياخد درجة ولا بيتخصم منه"}


# ---------------------------------------------------------------- 758) التناقض
NEGATIONS = ("لا", "غير", "ليس", "مش", "ما", "لم", "لن", "بدون")


def _has_negation(text: str, term: str) -> bool:
    tokens = normalise(text)
    target = set(correction._variants(normalise(term)[0])) if normalise(term) else set()
    for index, token in enumerate(tokens):
        if token in target or (correction._variants(token) & target):
            window = tokens[max(0, index - 2):index]
            expanded: set[str] = set()
            for word in window:
                expanded |= correction._variants(word)
            if expanded & set(NEGATIONS):
                return True
    return False


def contradictions(answer: str, model: "correction.Model") -> list[str]:
    """نفس الوحدة متنفية ومثبتة في نفس الإجابة: ده تناقض داخلي."""
    out = []
    for unit in units_of(model):
        for term in unit.terms:
            if _has_negation(answer, term) and _all_terms_in((term,), answer) and \
                    not _has_negation(answer, unit.terms[0] if unit.terms else term):
                out.append(f"«{term}» مثبت ومنفي في نفس الإجابة")
                break
    return out


# ---------------------------------------------------------------- 762) النفي المقلوب
def negation_flip(answer: str, expected: str) -> bool:
    """إجابة بتنفي اللي النموذج يثبته (أو العكس) — غلط مش صياغة تانية."""
    tokens_expected = [w for w in normalise(expected) if len(w) > 2]
    if not tokens_expected:
        return False
    for term in tokens_expected:
        if _has_negation(answer, term) and not _has_negation(expected, term):
            return True
    return False


# ---------------------------------------------------------------- 772) إملائي مؤثر
SPELLING_PAIRS = (("ض", "ظ"), ("ت", "ط"), ("س", "ص"), ("ذ", "ز"), ("ه", "ة"),
                  ("ا", "أ"), ("ي", "ى"), ("ق", "ك"))


def spelling_matters(answer: str, expected: str) -> list[str]:
    """فرق حرف بيغيّر الكلمة نفسها (ض/ظ) — مؤثر، مش شكل."""
    right = {w for w in normalise(expected) if len(w) > 2}
    left = {w for w in normalise(answer) if len(w) > 2}
    hits = []
    for word in right - left:
        for other in left - right:
            if len(word) != len(other):
                continue
            diffs = [(a, b) for a, b in zip(word, other) if a != b]
            if len(diffs) == 1 and any({a, b} in [set(pair) for pair in SPELLING_PAIRS]
                                       for a, b in diffs):
                hits.append(f"«{other}» بدل «{word}» — فرق حرف بيغيّر المعنى")
                break
    return hits


# ---------------------------------------------------------------- 778) الإجابة الجزئية
def part_scores(model: "correction.Model", answer: str,
                parts: dict[str, tuple[str, ...]] | None = None) -> dict:
    """درجة كل جزء من السؤال على حدة، والجزء اللي متحققش بيتسمّى."""
    groups = parts or {unit.text: unit.terms for unit in units_of(model)}
    rows = []
    for name, terms in groups.items():
        point = correction.Point(name, 1.0, tuple(terms))
        ok = correction._covered(point, answer)
        rows.append({"part": name, "state": "متحقق" if ok else "لم يتحقق"})
    done = [row["part"] for row in rows if row["state"] == "متحقق"]
    missing = [row["part"] for row in rows if row["state"] != "متحقق"]
    return {"rows": rows, "done": done, "missing": missing,
            "line": f"{len(done)} من {len(rows)} جزء"}


# ---------------------------------------------------------------- 779) سؤال مجاور
QUESTION_STOP = ("ما", "ماذا", "إيه", "ايه", "اذكر", "عدد", "عدّد", "لماذا", "ليه",
                 "كيف", "ازاي", "إزاي", "متى", "أين", "فين", "من", "هل", "اشرح",
                 "علل", "وضح", "قارن")


def asked_topic(question: str) -> set[str]:
    """موضوع السؤال: كلماته بعد استبعاد أدوات السؤال."""
    words = [w for w in normalise(question) if w not in QUESTION_STOP and len(w) > 2]
    return set(words)


def answers_the_question(question: str, answer: str, *,
                         other_questions: tuple[str, ...] = ()) -> dict:
    """الإجابة بترد على السؤال ده، ولا على سؤال مجاور بمعلومة صحيحة؟"""
    topic = asked_topic(question)
    body = set(normalise(answer))
    if topic & body:
        return {"answers": True, "why": "فيه كلمات من موضوع السؤال"}
    for other in other_questions:
        other_topic = asked_topic(other)
        if other_topic and other_topic & body:
            return {"answers": False,
                    "why": f"المعلومة تخص سؤال تاني: «{other.strip()[:60]}»"}
    return {"answers": False, "why": "الإجابة مفيش فيها موضوع السؤال"}


# ---------------------------------------------------------------- 780) اذكر / اشرح
REASON_WORDS = ("لأن", "لان", "بسبب", "حتى", "إذ", "اذ", "لذلك", "نتيجة",
                "because", "since", "so that")


def required_level(question: str) -> str:
    """مستوى الاستجابة المطلوب من صيغة السؤال."""
    low = (question or "")
    if any(word in low for word in ("اشرح", "فسر", "وضح", "علل", "لماذا", "ليه")):
        return "explain"
    return "mention"


def level_ok(answer: str, level: str) -> dict:
    body = (answer or "").strip()
    if level == "mention":
        return {"ok": bool(body), "why": "المطلوب ذكر المعلومة"}
    has_reason = any(word in body for word in REASON_WORDS)
    long_enough = len(normalise(body)) >= 5
    return {"ok": bool(body) and (has_reason or long_enough),
            "why": "المطلوب تفسير أو تعليل، مش اسم بس" if not (has_reason or long_enough)
                   else "فيه تعليل"}


# ---------------------------------------------------------------- 782) النتيجة والتعليل
def split_reason(answer: str) -> dict:
    """فصل النتيجة عن التعليل اللي قدّمه الطالب."""
    body = (answer or "").strip()
    for marker in REASON_WORDS:
        index = body.find(marker)
        if index > 0:
            return {"result": body[:index].strip(" ،.:"),
                    "reason": body[index:].strip()}
    return {"result": body, "reason": ""}


def grade_result_and_reason(answer: str, expected_result: str, expected_reason: str) -> dict:
    """درجة النتيجة ودرجة التعليل منفصلين: نتيجة صح بسبب غلط مش درجة كاملة."""
    parts = split_reason(answer)
    result_ok = same_meaning(parts["result"], expected_result)
    reason_ok = bool(parts["reason"]) and same_meaning(parts["reason"], expected_reason)
    if result_ok and reason_ok:
        verdict = RIGHT
    elif result_ok:
        verdict = "النتيجة صح والتعليل غلط"
    elif reason_ok:
        verdict = "التعليل صح والنتيجة غلط"
    else:
        verdict = WRONG
    return {"result_ok": result_ok, "reason_ok": reason_ok, "verdict": verdict,
            "score": round((1.0 if result_ok else 0.0) + (1.0 if reason_ok else 0.0), 2),
            "of": 2.0, "result": parts["result"], "reason": parts["reason"]}
