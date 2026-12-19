"""المصطلح والتشكيل والإعراب: فروق لغوية بتحوّل «صح» لـ«غلط» أو العكس.

الغرض إن التصحيح يفرّق بين:
- مرادف مقبول في المادة دي (بيتقبل) ومرادف قريب لكن دلالته مختلفة (بيترفض).
- خطأ تشكيل شكلي (مش بيخصم) وخطأ تشكيل بيغيّر المعنى (بيخصم).
- وجه إعرابي معتمد في السياق (بيتقبل) ووجه شكلي بيخرّب المعنى (بيترفض).
- كلمة ممكن تتقرأ بأكتر من قراءة من OCR أو خط اليد: مش بنخصم على الاحتمال.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .memory import normalise

DIACRITICS = "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0653\u0654\u0655\u0670"


def bare(word: str) -> str:
    return "".join(ch for ch in (word or "") if ch not in DIACRITICS)


# ---------------------------------------------------------------- 764/765 المرادفات
@dataclass
class SynonymBook:
    """مرادفات مقبولة لكل مادة/باب، ومرادفات مرفوضة بفرقها العلمي."""

    accepted: dict[str, dict[str, tuple[str, ...]]] = field(default_factory=dict)
    rejected: dict[str, dict[str, str]] = field(default_factory=dict)

    def allow(self, subject: str, term: str, *synonyms: str) -> None:
        self.accepted.setdefault(subject, {})[term] = tuple(synonyms)

    def refuse(self, subject: str, term: str, other: str, *, why: str) -> None:
        self.rejected.setdefault(subject, {})[f"{term}|{other}"] = why

    def is_accepted(self, subject: str, term: str, candidate: str) -> bool:
        if candidate == term:
            return True
        return candidate in self.accepted.get(subject, {}).get(term, ())

    def why_rejected(self, subject: str, term: str, candidate: str) -> str:
        return self.rejected.get(subject, {}).get(f"{term}|{candidate}", "")

    def judge(self, subject: str, term: str, candidate: str) -> dict:
        if self.is_accepted(subject, term, candidate):
            return {"verdict": "مقبول", "why": "مرادف معتمد في المادة"}
        why = self.why_rejected(subject, term, candidate)
        if why:
            return {"verdict": "مرفوض", "why": why}
        return {"verdict": "غير محسوم", "why": "مفيش علاقة مسجلة بين المصطلحين"}


# ---------------------------------------------------------------- 766/767 التشكيل
# كلمات بيتغير معناها بالحركة (حدود صغيرة، واللي مش موجود بيتعامل شكليًا)
MEANING_BY_VOWEL: dict[str, dict[str, str]] = {
    "علم": {"عَلِم": "فهم", "عَلَم": "راية", "عِلْم": "معرفة"},
    "كتب": {"كَتَب": "أنجز الكتابة", "كُتُب": "جمع كتاب"},
    "قدم": {"قَدِم": "وصل", "قَدَم": "عضو الجسم"},
}


def vowel_meaning(word: str) -> str:
    return MEANING_BY_VOWEL.get(bare(word), {}).get(word, "")


def diacritic_effect(answer: str, expected: str) -> dict:
    """هل فرق التشكيل بيغيّر المعنى/الإعراب، ولا شكلي بس؟"""
    if bare(answer) != bare(expected):
        return {"kind": "different", "why": "الحروف نفسها مختلفة — مش تشكيل"}
    if (answer or "").strip() == (expected or "").strip():
        return {"kind": "same", "why": "التشكيل مطابق"}
    answer_meaning, expected_meaning = vowel_meaning(answer), vowel_meaning(expected)
    if answer_meaning and expected_meaning and answer_meaning != expected_meaning:
        return {"kind": "meaning", "why": f"الحركة غيّرت المعنى: {expected_meaning} → {answer_meaning}",
                "deduct": True}
    if answer_meaning or expected_meaning:
        return {"kind": "meaning", "why": "الحركة بتغيّر دلالة الكلمة", "deduct": True}
    return {"kind": "formal", "why": "فرق تشكيل شكلي — مش بيخصم", "deduct": False}


# ---------------------------------------------------------------- 768/769 الإعراب
@dataclass(frozen=True)
class Face:
    """وجه إعرابي معتمد: العلامة، الدور، والشرط اللي بيميّزه."""

    label: str
    case: str            # مرفوع | منصوب | مجرور | مجزوم
    role: str            # فاعل | مفعول | مبتدأ | خبر | حال | تمييز ...
    condition: str = ""


ROLE_CASE = {"فاعل": "مرفوع", "نائب فاعل": "مرفوع", "مبتدأ": "مرفوع",
             "خبر": "مرفوع", "مفعول": "منصوب", "حال": "منصوب", "تمييز": "منصوب",
             "اسم إن": "منصوب", "خبر كان": "منصوب", "مجرور": "مجرور"}


def face_consistent(face: Face) -> bool:
    """العلامة والدور متوافقين؟ (فاعل منصوب = تناقض)"""
    wanted = ROLE_CASE.get(face.role, "")
    return not wanted or face.case == wanted


def pick_valid_face(answer: str, faces: list[Face]) -> dict:
    """أي وجه من الأوجه المعتمدة إجابة الطالب بتطابقه فعلًا."""
    body = set(normalise(answer))
    for face in faces:
        if not face_consistent(face):
            continue
        if set(normalise(face.case)) <= body and set(normalise(face.role)) <= body:
            return {"face": face.label, "ok": True,
                    "why": f"{face.role} {face.case} — وجه معتمد"}
    return {"face": "", "ok": False,
            "why": "الإجابة مش مطابقة لوجه معتمد في السياق"}


# ---------------------------------------------------------------- 773/774 القراءات
OCR_GROUPS = (("ب", "ت", "ث", "ن", "ي"), ("ج", "ح", "خ"), ("د", "ذ"),
              ("ر", "ز"), ("س", "ش"), ("ص", "ض"), ("ط", "ظ"), ("ع", "غ"), ("ف", "ق"))


def readings(word: str, *, limit: int = 40) -> list[str]:
    """كل القراءات المحتملة لكلمة فيها حروف متشابهة (حد أقصى للانفجار)."""
    out = {word}
    for index, char in enumerate(word):
        for group in OCR_GROUPS:
            if char in group:
                out |= {word[:index] + other + word[index + 1:] for other in group}
    return sorted(out)[:limit]


def ambiguous_match(answer: str, expected: str) -> dict:
    """كلمة ممكن تتقرأ بأكتر من قراءة: مش بنخصم على الاحتمال."""
    if bare(answer) == bare(expected):
        return {"ok": True, "why": "مطابق"}
    if expected in readings(answer) or answer in readings(expected):
        return {"ok": True, "why": "فرق حروف متشابهة — قراءة محتملة، مش خطأ"}
    return {"ok": False, "why": "الفرق مش في حروف متشابهة"}
