"""كشف لغة الرسالة: كيميت بيرد بلغة اللي بيكلمه، من غير ما حد يختار.

الطريقة: النص بيتحلّل بالحروف (سكريبت) الأول — عربي، عبري، سيريلي، يوناني،
هندي، تايلاندي، كانا/هان/هانجول — وبعدها كلمات وظيفية شائعة للغات اللاتينية
(إنجليزي/إسباني/فرنسي/ألماني/برتغالي/إيطالي/تركي/هولندي). الرسالة القصيرة
أو اللي كلها أرقام بترجع للغة الرسالة اللي قبلها.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# كلمات وظيفية: كفيلة تفرّق اللغات اللاتينية في جملة قصيرة.
STOPWORDS: dict[str, tuple[str, ...]] = {
    "en": ("the", "and", "you", "is", "are", "what", "how", "i", "my", "to",
           "of", "in", "it", "do", "does", "please", "can", "with", "for"),
    "es": ("el", "la", "los", "las", "que", "de", "y", "es", "un", "una",
           "por", "para", "con", "cómo", "como", "qué", "mi", "tu", "hola"),
    "fr": ("le", "la", "les", "des", "que", "et", "est", "un", "une", "pour",
           "avec", "je", "tu", "vous", "comment", "quoi", "bonjour", "s'il"),
    "de": ("der", "die", "das", "und", "ist", "nicht", "ich", "du", "wie",
           "was", "mit", "für", "ein", "eine", "bitte", "hallo"),
    "pt": ("o", "a", "os", "as", "que", "de", "e", "é", "um", "uma", "para",
           "com", "como", "você", "meu", "olá"),
    "it": ("il", "lo", "la", "gli", "che", "di", "e", "è", "un", "una", "per",
           "con", "come", "ciao", "mio"),
    "tr": ("ve", "bir", "bu", "ne", "nasıl", "için", "ile", "mi", "mı", "değil",
           "çok", "merhaba", "ben", "sen"),
    "nl": ("de", "het", "een", "en", "is", "niet", "ik", "jij", "hoe", "wat",
           "met", "voor", "hallo"),
    "id": ("yang", "dan", "di", "itu", "saya", "kamu", "apa", "bagaimana",
           "untuk", "dengan", "halo"),
    "sw": ("na", "ya", "ni", "kwa", "wa", "nini", "vipi", "habari", "mimi"),
}

RTL = ("ar", "he", "fa", "ur")

DEFAULT = "ar"


@dataclass(frozen=True)
class Guess:
    language: str
    confidence: float
    why: str = ""


def _script_counts(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for char in text:
        if char.isdigit() or char.isspace():
            continue
        code = ord(char)
        if 0x0600 <= code <= 0x06FF or 0x0750 <= code <= 0x077F:
            key = "arabic"
        elif 0x0590 <= code <= 0x05FF:
            key = "hebrew"
        elif 0x0400 <= code <= 0x04FF:
            key = "cyrillic"
        elif 0x0370 <= code <= 0x03FF:
            key = "greek"
        elif 0x0900 <= code <= 0x097F:
            key = "devanagari"
        elif 0x0E00 <= code <= 0x0E7F:
            key = "thai"
        elif 0x3040 <= code <= 0x30FF:
            key = "kana"
        elif 0xAC00 <= code <= 0xD7AF:
            key = "hangul"
        elif 0x4E00 <= code <= 0x9FFF:
            key = "han"
        elif char.isalpha():
            key = "latin"
        else:
            continue
        counts[key] = counts.get(key, 0) + 1
    return counts


_SCRIPT_LANG = {"arabic": "ar", "hebrew": "he", "greek": "el",
                "devanagari": "hi", "thai": "th"}


def _latin_language(words: list[str]) -> Guess:
    scores: dict[str, int] = {}
    for word in words:
        for code, words_set in STOPWORDS.items():
            if word in words_set:
                scores[code] = scores.get(code, 0) + 1
    if not scores:
        return Guess("en", 0.2, "لاتيني من غير كلمات دالة")
    best = max(scores, key=lambda code: scores[code])
    total = sum(scores.values())
    return Guess(best, round(scores[best] / max(1, total), 2), "كلمات دالة")


def detect(text: str, *, previous: str = "") -> Guess:
    """لغة النص. نص قصير أو أرقام = لغة الرسالة السابقة."""
    body = (text or "").strip()
    words = re.findall(r"[^\W\d_]+", body.lower(), flags=re.UNICODE)
    if not body:
        return Guess(previous or DEFAULT, 0.0, "نص فاضي")
    counts = _script_counts(body)
    if not counts:
        # أرقام ورموز بس: مفيش لغة في الرسالة نفسها
        return Guess(previous or DEFAULT, 0.1, "أرقام ورموز بس")

    script = max(counts, key=lambda key: counts[key])
    letters = sum(counts.values())
    share = counts[script] / max(1, letters)

    if script in ("kana",):
        return Guess("ja", round(share, 2), "كانا")
    if script == "hangul":
        return Guess("ko", round(share, 2), "هانجول")
    if script == "han":
        # هان لوحدها: صيني، إلا لو فيه كانا معاها (اتحسبت فوق)
        return Guess("zh", round(share, 2), "هان")
    if script == "cyrillic":
        ukrainian = sum(1 for char in body if char in "іїєґ")
        return Guess("uk" if ukrainian else "ru", round(share, 2), "سيريلي")
    if script == "latin":
        if len(words) <= 1:
            return Guess(previous or "en", 0.2, "كلمة واحدة لاتينية")
        return _latin_language(words)
    code = _SCRIPT_LANG.get(script)
    if code:
        return Guess(code, round(share, 2), script)

    # سكريبت غالب مش معروف: نرجع للسابق، وبعده للافتراضي
    if share < 0.4 and previous:
        return Guess(previous, 0.3, "سكريبت مختلط")
    return Guess(previous or DEFAULT, 0.3, "مش متأكد")


def detect_code(text: str, *, previous: str = "") -> str:
    return detect(text, previous=previous).language


def is_rtl(code: str) -> bool:
    return (code or "").split("-")[0].lower() in RTL


def mix(text: str) -> dict[str, int]:
    """توزيع الحروف على السكريبتات — للتشخيص ولاختبار الرسالة المختلطة."""
    return _script_counts(unicodedata.normalize("NFC", text or ""))
