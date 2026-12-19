"""«خليها إنجليزي» و«المظهر غامق»: تغيير الإعداد من الشات نفسه.

الغموض بيترجع فاضي — يعني «كلمني عن اللغة» مش أمر تغيير. واللغة مش قايمة
مقفولة: أي اسم لغة معروف أو أي كود BCP-47 صالح مقبول.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import appearance, i18n, settings as settings_mod

# أفعال تغيير صريحة بس: «عايز أتعلم إنجليزي» مش أمر تغيير لغة.
CHANGE_WORDS = ("خلي", "خليها", "خليه", "غير", "غيّر", "بدل", "بدّل",
                "حول", "حوّل", "switch", "change", "set", "make", "use")

LANGUAGE_WORDS = ("اللغة", "لغه", "لغة", "اتكلم", "كلمني", "language", "speak", "talk")

# كلام عن الذوق مش أمر: «بحب اللون الأزرق» مش طلب تغيير.
PREFERENCE_WORDS = ("بحب", "باحب", "يعجبني", "عاجبني", "مفضل", "أفضل", "افضل",
                    "like", "love", "prefer", "favourite", "favorite")

THEME_WORDS = ("مظهر", "المظهر", "ثيم", "الثيم", "لون", "اللون", "الوان", "ألوان",
               "theme", "colour", "color", "mode", "وضع")

LANGUAGE_ALIASES: dict[str, tuple[str, ...]] = {
    "ar": ("عربي", "عربى", "العربية", "arabic", "عرب"),
    "en": ("انجليزي", "إنجليزي", "انجليزى", "إنجليزى", "english", "انجلش"),
    "fr": ("فرنساوي", "فرنساوى", "فرنسي", "français", "french", "francais"),
    "es": ("اسباني", "إسباني", "spanish", "español", "espanol"),
}

# أسماء لغات شائعة بالعربي والإنجليزي → كود. أي كود BCP-47 صالح مقبول برضه.
LANGUAGE_NAMES: dict[str, str] = {
    "ياباني": "ja", "يابانى": "ja", "japanese": "ja",
    "صيني": "zh", "صينى": "zh", "chinese": "zh",
    "ألماني": "de", "الماني": "de", "german": "de",
    "روسي": "ru", "روسى": "ru", "russian": "ru",
    "تركي": "tr", "تركى": "tr", "turkish": "tr",
    "هندي": "hi", "هندى": "hi", "hindi": "hi",
    "كوري": "ko", "كورى": "ko", "korean": "ko",
    "برتغالي": "pt", "برتغالى": "pt", "portuguese": "pt",
    "إيطالي": "it", "ايطالي": "it", "italian": "it",
    "هولندي": "nl", "dutch": "nl", "إندونيسي": "id", "indonesian": "id",
    "سواحيلي": "sw", "swahili": "sw", "يوناني": "el", "greek": "el",
    "عبري": "he", "عبرى": "he", "hebrew": "he", "أوردو": "ur", "urdu": "ur",
    "فارسي": "fa", "persian": "fa", "تايلاندي": "th", "thai": "th",
    "أوكراني": "uk", "ukrainian": "uk", "بولندي": "pl", "polish": "pl",
}

MODE_ALIASES: dict[str, tuple[str, ...]] = {
    "dark": ("غامق", "ليلي", "داكن", "dark", "night"),
    "light": ("فاتح", "نهاري", "مضيء", "light", "day"),
}

PALETTE_ALIASES: dict[str, tuple[str, ...]] = {
    "cleopatra": ("كليوباترا", "ذهبي", "gold", "cleopatra"),
    "nile": ("النيل", "نيل", "تركواز", "nile", "teal"),
    "papyrus": ("البردية", "بردية", "بردي", "papyrus", "sand"),
    "lapis": ("اللازورد", "لازورد", "أزرق", "ازرق", "lapis", "blue"),
    "alabaster": ("الرخام", "رخام", "محايد", "alabaster", "marble"),
}


@dataclass(frozen=True)
class Change:
    kind: str           # language | appearance
    value: str          # كود اللغة أو مفتاح المظهر
    mode: str = ""


def _has(text: str, words: tuple[str, ...]) -> bool:
    return any(word in text for word in words)


def _language_in(body: str) -> str:
    for code, words in LANGUAGE_ALIASES.items():
        if _has(body, words):
            return code
    for name, code in LANGUAGE_NAMES.items():
        if name in body:
            return code
    for token in re.findall(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", body):
        if i18n.is_valid(token):
            return i18n.normalise_code(token)
    return ""


def parse(text: str) -> Change | None:
    """أمر تغيير واضح، أو None (سؤال/كلام عادي مش أمر)."""
    body = (text or "").strip().lower()
    if not body:
        return None
    has_change = _has(body, CHANGE_WORDS)
    has_theme_word = _has(body, THEME_WORDS)
    has_language_word = _has(body, LANGUAGE_WORDS)
    if not (has_change or has_theme_word or has_language_word):
        return None
    if _has(body, PREFERENCE_WORDS) and not has_change:
        return None

    language_hit = _language_in(body)
    if language_hit and (has_language_word or has_change):
        return Change("language", language_hit)

    mode = ""
    for key, words in MODE_ALIASES.items():
        if _has(body, words):
            mode = key
            break
    palette = ""
    for key, words in PALETTE_ALIASES.items():
        if _has(body, words):
            palette = key
            break
    if (mode or palette) and (has_theme_word or has_change):
        return Change("appearance", palette, mode)
    return None


def apply(change: Change, store: settings_mod.SettingsStore, person_id: str) -> str:
    """بيغيّر ويحفظ، وبيرد بلغة الشخص بعد التغيير."""
    if change.kind == "language":
        current = store.set_language(person_id, change.value)
        label = i18n.language(current.language).label
        return current.t("language_set", label=label)
    current = store.set_appearance(person_id, palette=change.value or None,
                                   mode=change.mode or None)
    label = appearance.PALETTES[current.palette].label_ar
    mode_label = current.t("mode_light" if current.mode == "light" else "mode_dark")
    return current.t("theme_set", label=f"{label} — {mode_label}")


def handle(text: str, store: settings_mod.SettingsStore | None,
           person_id: str) -> str:
    """نص الرد لو الأمر مفهوم، وإلا نص فاضي."""
    if store is None:
        return ""
    change = parse(text)
    if change is None:
        return ""
    try:
        return apply(change, store, person_id)
    except settings_mod.SettingsError as exc:
        return str(exc)
