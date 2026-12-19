"""لغات الواجهة والردود: أي كود لغة، مش قايمة مقفولة.

القاعدة: مفيش نص عربي مكتوب جوه الكود التنفيذي. اللي بيتغير مع اللغة بيتنادى
بمفتاح من هنا. أي كود BCP-47 مقبول (`ja`، `ja-JP`، `pt-BR`): لو النص مش
موجود بلغته، بيتترجم مرة واحدة بالموديل ويتخزن في كاش، ولو الترجمة فشلت
بيرجع للعربي — من غير ما يرمي استثناء في وسط رد.
"""
from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass

LANG_RE = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")

# لغات بتتكتب من اليمين للشمال (الأساس بتاع الكود، مش الكود كامل).
RTL_BASE = frozenset({"ar", "he", "fa", "ur", "ps", "sd", "ug", "yi", "dv",
                      "ckb", "ku", "nqo", "arc", "syr", "rhg", "prs", "glk",
                      "mzn", "bal", "bgn", "khw"})

# لغات بأرقام شرقية (٠١٢٣): الباقي بيلبس أرقام لاتينية.
EASTERN_DIGITS_BASE = frozenset({"ar", "fa", "ur", "ps", "sd", "ckb", "prs",
                                 "glk", "mzn", "bal", "bn", "mr", "ne", "hi",
                                 "th", "my", "km", "lo"})


@dataclass(frozen=True)
class Language:
    code: str
    label: str          # اسم اللغة بلغتها
    label_en: str
    rtl: bool = False


# الأربعة اللي عندهم نصوص جاهزة. أي كود تاني مقبول برضه — بيتترجم وقت الحاجة.
LANGUAGES: dict[str, Language] = {
    "ar": Language("ar", "العربية", "Arabic", rtl=True),
    "en": Language("en", "English", "English"),
    "fr": Language("fr", "Français", "French"),
    "es": Language("es", "Español", "Spanish"),
}

BUILTIN = frozenset(LANGUAGES)

DEFAULT_LANGUAGE = "ar"

STRINGS: dict[str, dict[str, str]] = {
    "no_model": {
        "ar": "الحاجة دي محتاجة الموديل، ومفيش موديل متوصّل دلوقتي — مش هخمّن.",
        "en": "This needs the model, and no model is connected right now — I won't guess.",
        "fr": "Cela demande le modèle, et aucun modèle n'est connecté — je ne vais pas deviner.",
        "es": "Esto necesita el modelo, y no hay modelo conectado ahora — no voy a adivinar.",
    },
    "model_failed": {
        "ar": "الموديل مش راضي يرد دلوقتي — مش هخمّن.",
        "en": "The model won't answer right now — I won't guess.",
        "fr": "Le modèle ne répond pas pour l'instant — je ne vais pas deviner.",
        "es": "El modelo no responde ahora — no voy a adivinar.",
    },
    "numbers_caveat": {
        "ar": "(الأرقام دي من غير مصدر عندي — راجعها قبل ما تعتمد عليها.)",
        "en": "(These numbers have no source on my side — check them before relying on them.)",
        "fr": "(Ces chiffres n'ont pas de source de mon côté — vérifiez-les.)",
        "es": "(Estos números no tienen fuente de mi parte — revísalos.)",
    },
    "too_long": {
        "ar": "الرسالة طويلة أوي — قسّمها على رسالتين وأنا أرد على كل واحدة.",
        "en": "That message is too long — split it into two and I'll answer each one.",
        "fr": "Message trop long — coupez-le en deux et je répondrai à chacun.",
        "es": "El mensaje es muy largo — divídelo en dos y responderé a cada uno.",
    },
    "empty_message": {
        "ar": "قولّي محتاج إيه.",
        "en": "Tell me what you need.",
        "fr": "Dites-moi ce qu'il vous faut.",
        "es": "Dime qué necesitas.",
    },
    "empty_answer": {
        "ar": "الموديل رجع فاضي — مش هكمّل من عندي.",
        "en": "The model came back empty — I won't fill it in myself.",
        "fr": "Le modèle est revenu vide — je ne vais pas compléter.",
        "es": "El modelo volvió vacío — no voy a rellenarlo.",
    },
    "invented_history": {
        "ar": "مش هقول إن فيه حاجة حصلت قبل كده — مفيش سجل عندي.",
        "en": "I won't claim something happened before — I have no record of it.",
        "fr": "Je ne dirai pas que quelque chose s'est produit avant — je n'ai aucun historique.",
        "es": "No diré que algo pasó antes — no tengo registro.",
    },
    "claim_without_result": {
        "ar": "(الكلام ده من غير نتيجة متحققة — راجعه.)",
        "en": "(This has no verified result behind it — check it.)",
        "fr": "(Ceci n'a pas de résultat vérifié — vérifiez-le.)",
        "es": "(Esto no tiene un resultado verificado — revísalo.)",
    },
    "stopped_here": {
        "ar": "وقفت هنا",
        "en": "I stopped here",
        "fr": "Je me suis arrêté ici",
        "es": "Me detuve aquí",
    },
    "language_set": {
        "ar": "اللغة بقت: {label}",
        "en": "Language set to: {label}",
        "fr": "Langue réglée sur : {label}",
        "es": "Idioma cambiado a: {label}",
    },
    "theme_set": {
        "ar": "المظهر بقى: {label}",
        "en": "Appearance set to: {label}",
        "fr": "Apparence réglée sur : {label}",
        "es": "Apariencia cambiada a: {label}",
    },
    "unknown_language": {
        "ar": "اللغة دي مش موجودة. المتاح: {options}",
        "en": "That language isn't available. Available: {options}",
        "fr": "Cette langue n'est pas disponible. Disponibles : {options}",
        "es": "Ese idioma no está disponible. Disponibles: {options}",
    },
    "unknown_theme": {
        "ar": "المظهر ده مش موجود. المتاح: {options}",
        "en": "That appearance isn't available. Available: {options}",
        "fr": "Cette apparence n'est pas disponible. Disponibles : {options}",
        "es": "Esa apariencia no está disponible. Disponibles: {options}",
    },
    "mode_light": {"ar": "فاتح", "en": "Light", "fr": "Clair", "es": "Claro"},
    "mode_dark": {"ar": "غامق", "en": "Dark", "fr": "Sombre", "es": "Oscuro"},
}


def normalise_code(code: str) -> str:
    """كود لغة قياسي: `JA_jp` → `ja-JP`. الفاضي والغريب بيرجع للافتراضي."""
    raw = (code or "").strip().replace("_", "-")
    if not raw or not LANG_RE.match(raw):
        return DEFAULT_LANGUAGE
    parts = raw.split("-")
    base = parts[0].lower()
    rest = [p.upper() if len(p) == 2 else p for p in parts[1:]]
    return "-".join([base] + rest)


def base_of(code: str) -> str:
    return normalise_code(code).split("-")[0]


def language(code: str) -> Language:
    """أي كود لغة: الأربعة المعروفين بأسمائهم، وغيرهم بكوده نفسه."""
    key = normalise_code(code)
    if key in LANGUAGES:
        return LANGUAGES[key]
    if key.split("-")[0] in LANGUAGES and key != key.split("-")[0]:
        known = LANGUAGES[key.split("-")[0]]
        return Language(key, known.label, known.label_en, known.rtl)
    return Language(key, key, key, rtl=is_rtl(key))


def is_rtl(code: str) -> bool:
    return base_of(code) in RTL_BASE


def is_valid(code: str) -> bool:
    return bool(LANG_RE.match((code or "").strip().replace("_", "-")))


class TranslationCache:
    """كاش الترجمة: لكل لغة، مفتاح → نص. في الذاكرة أو على القرص."""

    def __init__(self, path: str = "") -> None:
        self.path = path
        self._lock = threading.RLock()
        self._data: dict[str, dict[str, str]] = {}
        self._db = None
        if path:
            import sqlite3

            self._db = sqlite3.connect(path, check_same_thread=False, timeout=10)
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS translations ("
                " lang TEXT NOT NULL, key TEXT NOT NULL, text TEXT NOT NULL,"
                " PRIMARY KEY (lang, key))")

    def get(self, lang: str, key: str) -> str:
        lang = normalise_code(lang)
        with self._lock:
            if lang in self._data and key in self._data[lang]:
                return self._data[lang][key]
        if self._db is not None:
            row = self._db.execute(
                "SELECT text FROM translations WHERE lang=? AND key=?",
                (lang, key)).fetchone()
            if row:
                with self._lock:
                    self._data.setdefault(lang, {})[key] = row[0]
                return row[0]
        return ""

    def put(self, lang: str, key: str, text: str) -> None:
        lang = normalise_code(lang)
        if not text:
            return
        with self._lock:
            self._data.setdefault(lang, {})[key] = text
            if self._db is not None:
                self._db.execute(
                    "INSERT INTO translations (lang, key, text) VALUES (?,?,?)"
                    " ON CONFLICT(lang, key) DO UPDATE SET text=excluded.text",
                    (lang, key, text))
                self._db.commit()

    def known(self, lang: str) -> set[str]:
        lang = normalise_code(lang)
        with self._lock:
            keys = set(self._data.get(lang, {}))
        if self._db is not None:
            keys |= {row[0] for row in self._db.execute(
                "SELECT key FROM translations WHERE lang=?", (lang,))}
        return keys


_CACHE = TranslationCache()


def cache() -> TranslationCache:
    return _CACHE


def use_cache(new_cache: TranslationCache) -> TranslationCache:
    global _CACHE
    _CACHE = new_cache
    return _CACHE


TRANSLATE_PROMPT = (
    "ترجم القيم دي لِلغة {target}. رجّع JSON بس: مفتاح → نص مترجم، بنفس "
    "المفاتيح، ومن غير أي شرح. النص اللي فيه {{...}} سايبه زي ما هو:\n{payload}")


def translate_missing(lang: str, model, *, keys=None,
                      cache_obj: TranslationCache | None = None) -> int:
    """بيترجم النصوص الناقصة مرة واحدة بالموديل ويحفظها. بيرجّع عدد المترجم."""
    lang = normalise_code(lang)
    if lang == DEFAULT_LANGUAGE or base_of(lang) == DEFAULT_LANGUAGE:
        return 0
    store = cache_obj or _CACHE
    wanted = keys or list(STRINGS)
    done = store.known(lang)
    missing = {k: STRINGS[k][DEFAULT_LANGUAGE] for k in wanted
               if k not in done and k in STRINGS}
    if not missing:
        return 0
    if model is None:
        return 0
    prompt = TRANSLATE_PROMPT.format(target=lang,
                                     payload=json.dumps(missing, ensure_ascii=False))
    try:
        raw = model(prompt)
        data = json.loads(raw) if isinstance(raw, str) else dict(raw or {})
    except Exception:  # noqa: BLE001 — ترجمة فاشلة = عربي، مش استثناء
        return 0
    if not isinstance(data, dict):
        return 0
    count = 0
    for key, value in data.items():
        if key in missing and isinstance(value, str) and value.strip():
            store.put(lang, key, value.strip())
            count += 1
    return count


class Translator:
    """ترجمة بمفتاح: اللغة المطلوبة، وبعدها العربي، وبعدها المفتاح نفسه."""

    def __init__(self, language: str = DEFAULT_LANGUAGE, *,
                 cache_obj: TranslationCache | None = None, model=None) -> None:
        self.language = normalise_code(language)
        self._cache = cache_obj or _CACHE
        self._model = model
        self._tried = False

    @property
    def rtl(self) -> bool:
        return is_rtl(self.language)

    def _lookup(self, key: str) -> str:
        entry = STRINGS.get(key)
        if entry is None:
            return ""
        exact = entry.get(self.language)
        if exact:
            return exact
        cached = self._cache.get(self.language, key)
        if cached:
            return cached
        base = entry.get(base_of(self.language))
        if base:
            return base
        return ""

    def __call__(self, key: str, **values) -> str:
        text = self._lookup(key)
        if not text and not self._tried and self._model is not None:
            # أول استخدام: بنترجم كل الناقص مرة واحدة، وبعدها الكاش بيكفي.
            self._tried = True
            translate_missing(self.language, self._model, cache_obj=self._cache)
            text = self._lookup(key)
        if not text:
            entry = STRINGS.get(key)
            if entry is None:
                return key
            text = entry.get(DEFAULT_LANGUAGE) or key
        try:
            return text.format(**values) if values else text
        except (KeyError, IndexError):
            return text

    def has(self, key: str) -> bool:
        return bool(self._lookup(key))


def translator(language: str = DEFAULT_LANGUAGE, *, model=None,
               cache_obj: TranslationCache | None = None) -> Translator:
    return Translator(language, model=model, cache_obj=cache_obj)


def available() -> list[dict[str, str]]:
    return [{"code": lang.code, "label": lang.label, "label_en": lang.label_en,
             "rtl": lang.rtl} for lang in LANGUAGES.values()]


def is_known(language: str) -> bool:
    """أي كود لغة صالح مقبول — مش قايمة مقفولة."""
    return is_valid(language)


def describe(language: str) -> dict[str, object]:
    lang = globals()["language"](language)
    return {"code": lang.code, "label": lang.label, "label_en": lang.label_en,
            "rtl": lang.rtl, "builtin": lang.code.split("-")[0] in BUILTIN}


# ---- الأرقام والتواريخ بتتبع اللغة -------------------------------------
WESTERN = "0123456789"
EASTERN = "٠١٢٣٤٥٦٧٨٩"
THOUSANDS = {"ar": "٬", "fa": "٬", "ur": "٬", "ps": "٬", "bn": ",", "hi": ",",
             "fr": " ", "de": ".", "es": ".", "it": ".", "pt": ".", "ru": " "}
DECIMAL = {"ar": "٫", "fa": "٫", "ur": "٫", "ps": "٫", "fr": ",", "de": ",",
           "es": ",", "it": ",", "pt": ",", "ru": ","}

MONTHS = {
    "ar": ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو",
           "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"),
    "en": ("January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"),
    "fr": ("janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"),
    "es": ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
           "agosto", "septiembre", "octubre", "noviembre", "diciembre"),
    "ja": ("1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月",
           "10月", "11月", "12月"),
    "de": ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
           "August", "September", "Oktober", "November", "Dezember"),
    "ru": ("января", "февраля", "марта", "апреля", "мая", "июня", "июля",
           "августа", "сентября", "октября", "ноября", "декабря"),
    "th": ("มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
           "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"),
}


def _digits(lang: str) -> str:
    return EASTERN if base_of(lang) in EASTERN_DIGITS_BASE else WESTERN


def format_number(value, code: str = DEFAULT_LANGUAGE, *, decimals: int = 0,
                  grouping: bool = True) -> str:
    """الأرقام بلغة القارئ: ١٢٬٣٤٥ بالعربي، 12,345 بالإنجليزي."""
    lang = normalise_code(code)
    base = base_of(lang)
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    text = f"{number:,.{decimals}f}" if grouping else f"{number:.{decimals}f}"
    thousands = THOUSANDS.get(base, ",")
    decimal = DECIMAL.get(base, ".")
    text = text.replace(",", "\x00").replace(".", decimal).replace("\x00", thousands)
    digits = _digits(lang)
    if digits == EASTERN:
        text = text.translate(str.maketrans(WESTERN, EASTERN))
    return text


def format_date(value, code: str = DEFAULT_LANGUAGE) -> str:
    """التاريخ بلغة القارئ: ١٣ ديسمبر ٢٠٢٦ / 13 December 2026."""
    lang = normalise_code(code)
    base = base_of(lang)
    try:
        day, month, year = value.day, value.month, value.year
    except AttributeError:
        return str(value)
    months = MONTHS.get(base)
    day_text = format_number(day, lang, grouping=False)
    year_text = format_number(year, lang, grouping=False)   # السنة من غير فاصل
    if not months:
        return f"{year_text}-{format_number(month, lang):>2}-{day_text}" \
            if False else f"{year_text}-{month:02d}-{day:02d}"
    month_name = months[month - 1]
    if base == "ja":
        return f"{year_text}年{month_name}{day_text}日"
    if base == "th":
        return f"{day_text} {month_name} {year_text}"
    return f"{day_text} {month_name} {year_text}"
