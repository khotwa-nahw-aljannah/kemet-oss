"""فروق الكتابة في التصحيح: الضبط مقابل الكلمة، الرسم الإملائي المقبول، أثر الترقيم،
تعدد المصطلحات للباب الواحد، وصيغة المفرد والجمع.

بنود دفعة ٧ (medium): ٧٧٠، ٧٧١، ٧٧٥، ٧٧٦، ٧٧٧.
"""
from __future__ import annotations

import re

_DIACRITICS = re.compile(r"[\u064b-\u0652\u0670]")


def bare(text: str) -> str:
    """النص بدون تشكيل."""
    return _DIACRITICS.sub("", str(text or "")).strip()


_BROKEN_PLURALS = {"طلاب": "طالب", "كتب": "كتاب", "أقلام": "قلم", "دروس": "درس",
                   "مسائل": "مسألة", "أبواب": "باب", "رجال": "رجل", "أبناء": "ابن"}


def _letters(text: str) -> str:
    """حروف وبس: بدون ترقيم ولا مسافات — عشان مقارنة الكلام مش مقارنة الترقيم."""
    return re.sub(r"[^\u0621-\u064aA-Za-z0-9]+", "", bare(text))


def _stem(word: str) -> str:
    """جذر تقريبي: بدون «ال» والتعريف والتنوين ولاحقات الجمع الشائعة."""
    w = bare(word)
    for pre in ("وال", "بال", "كال", "فال", "ال"):
        if w.startswith(pre) and len(w) - len(pre) >= 3:
            w = w[len(pre):]
            break
    if w in _BROKEN_PLURALS:
        return _BROKEN_PLURALS[w]
    for suf in ("ات", "ون", "ين", "ان", "ها", "هم", "ه", "ة", "ي", "ا", "و"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)]
            break
    return w


# ---------------------------------------------------------------- ٧٧٠ الضبط مقابل الكلمة

def classify_error(student: str, expected: str) -> dict:
    """الكلمة صح والضبط غلط ≠ الكلمة نفسها غلط (البند ٧٧٠)."""
    got, want = str(student or "").strip(), str(expected or "").strip()
    if got == want:
        return {"kind": "مطابق", "ok": True, "verdict": "الكلمة والضبط صح"}
    if bare(got) == bare(want):
        return {"kind": "ضبط", "ok": False,
                "verdict": "الكلمة صح والضبط هو الغلط — الخصم على الضبط بس"}
    return {"kind": "كلمة", "ok": False, "verdict": "الكلمة نفسها مختلفة"}


# ---------------------------------------------------------------- ٧٧١ الرسم الإملائي

_ORTHO = {"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه"}


def _ortho(text: str) -> str:
    out = bare(text)
    for a, b in _ORTHO.items():
        out = out.replace(a, b)
    return re.sub(r"\s+", "", out)


def accepted_spelling(student: str, expected: str, variants=None) -> dict:
    """الرسم الإملائي المعتبر بيتقبل، والمختلف فعلاً بيترفض (البند ٧٧١)."""
    got = str(student or "").strip()
    want = str(expected or "").strip()
    if got == want:
        return {"accepted": True, "how": "مطابق", "verdict": "نفس الرسم"}
    for variant in variants or []:
        if got == str(variant).strip():
            return {"accepted": True, "how": "وجه معتمد",
                    "verdict": f"«{got}» وجه إملائي معتمد للنموذج"}
    if _ortho(got) == _ortho(want):
        return {"accepted": True, "how": "رسم مكافئ",
                "verdict": "اختلاف في الهمزة أو التاء المربوطة بس — رسم مقبول"}
    return {"accepted": False, "how": "مختلف", "verdict": "الرسم مختلف مش مجرد وجه إملائي"}


# ---------------------------------------------------------------- ٧٧٥ الترقيم

_STRONG = ".:!؟"
_WEAK = ",،؛"


def punctuation_effect(student: str, expected: str) -> dict:
    """علامة الترقيم اللي بتغيّر تقسيم المعنى بتتعامل كخطأ، واللي شكل بس لا (البند ٧٧٥)."""
    got = str(student or "").strip()
    want = str(expected or "").strip()
    if got == want:
        return {"changed": False, "kind": "مطابق", "verdict": "الترقيم مطابق"}
    got_parts = len([c for c in got if c in _STRONG])
    want_parts = len([c for c in want if c in _STRONG])
    if _letters(got) != _letters(want):
        return {"changed": True, "kind": "كلمات",
                "verdict": "الكلام نفسه مختلف — مش مسألة ترقيم"}
    if got_parts != want_parts:
        return {"changed": True, "kind": "معنى",
                "verdict": f"عدد الجمل اتغير ({want_parts} ← {got_parts}) — "
                           f"الترقيم بيغيّر تقسيم المعنى"}
    if [c for c in got if c in _WEAK] != [c for c in want if c in _WEAK]:
        return {"changed": True, "kind": "شكل",
                "verdict": "فرق في الفاصلة أو الفاصلة المنقوطة بس — مش بيغيّر المعنى"}
    return {"changed": False, "kind": "شكل", "verdict": "فرق ترقيم شكلي"}


# ---------------------------------------------------------------- ٧٧٦ تعدد المصطلحات

def term_variants(term: str, book_terms) -> dict:
    """المصطلح ليه أكتر من تسمية معتمدة في نفس الباب (البند ٧٧٦)."""
    got = str(term or "").strip()
    matches = [t for t in book_terms or [] if bare(t) == bare(got)]
    if matches:
        return {"known": True, "canonical": matches[0], "variants": matches,
                "verdict": f"«{got}» تسمية معتمدة (المعتمد: {matches[0]})"}
    near = [t for t in book_terms or [] if _stem(t) == _stem(got) and len(_stem(got)) >= 3]
    if near:
        return {"known": True, "canonical": near[0], "variants": near,
                "verdict": f"«{got}» قريبة من التسمية المعتمدة «{near[0]}» — "
                           f"تتحسب لو المقصود واحد"}
    return {"known": False, "canonical": None, "variants": [],
            "verdict": f"«{got}» مش من مصطلحات الباب"}


# ---------------------------------------------------------------- ٧٧٧ المفرد والجمع

def number_form_ok(student: str, expected: str) -> dict:
    """المفرد والجمع بيقبلوا لو المقصود واحد (البند ٧٧٧)."""
    got, want = str(student or "").strip(), str(expected or "").strip()
    if bare(got) == bare(want):
        return {"ok": True, "why": "مطابق", "verdict": "نفس الصيغة"}
    if _stem(got) and _stem(got) == _stem(want):
        return {"ok": True, "why": "مفرد/جمع",
                "verdict": f"«{got}» و«{want}» مفرد وجمع لنفس الكلمة — مقبول"}
    return {"ok": False, "why": "مختلف", "verdict": "الصيغتين مش لنفس الكلمة"}
