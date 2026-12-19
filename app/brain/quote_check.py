"""تحقق الاقتباس: كل قطعة استرجاع تاخد [n]، والرد مايستشهدش بحاجة مش موجودة."""

from __future__ import annotations

import json
import re

MARKER = re.compile(r"\[(\d{1,2})\]")
QUOTE = re.compile(r"[«\"]([^»\"]{8,400})[»\"]")
MIN_QUOTE_WORDS = 3
MIN_RUN_WORDS = 4


def _normalise(text: str) -> str:
    text = re.sub(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]", "", str(text or ""))
    for source, target in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"),
                           ("ى", "ي"), ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")):
        text = text.replace(source, target)
    text = re.sub(r"[^\u0621-\u064a0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def number_sources(hits: list[dict]) -> list[dict]:
    """بيضيف رقم لكل مصدر — اللي الموديل بيستشهد بيه."""
    numbered = []
    for index, hit in enumerate(hits or [], start=1):
        numbered.append({**hit, "marker": f"[{index}]", "index": index})
    return numbered


def _found_in(quote: str, body: str) -> bool:
    needle = _normalise(quote)
    if len(needle.split()) < MIN_QUOTE_WORDS:
        return True
    return needle in _normalise(body)


def _bare(text: str) -> str:
    """نص من غير ترقيم ولا زيادة مسافات، للمقارنة الحرفية."""
    body = re.sub(r"[^\w\s]", " ", _normalise(text))
    return re.sub(r"\s+", " ", body).strip()


def _run_found(text: str, body: str) -> bool:
    words = _normalise(text).split()[-12:]
    if len(words) < MIN_RUN_WORDS:
        # اقتباس قصير (٣ كلمات أو أقل): بيتطابق كله على المقطع، من غير
        # ترقيم. قبل كده كان بيرجع False دايمًا لأن طوله أقل من طول التشغيل
        # المطلوب، فـ«صلاة الفجر ركعتان [1]» كان بيتشطب وهو حرفي في المقطع.
        # (١٧ ديسمبر ٢٠٢٦ — ١٨ حالة من ٢٠٠٠٠ في شجرة الوالد.)
        phrase = _bare(text)
        return bool(phrase) and phrase in _bare(body)
    haystack = _normalise(body)
    for start in range(0, len(words) - MIN_RUN_WORDS + 1):
        run = " ".join(words[start:start + MIN_RUN_WORDS])
        if run and run in haystack:
            return True
    return False


def verify(reply: str, hits: list[dict]) -> dict | None:
    """بيرجع None لو كل الاستشهادات سليمة، وإلا الرد المصحح + اللي اتشال."""
    text = str(reply or "")
    if not MARKER.search(text):
        return None
    bodies = {index: str(hit.get("body") or "")
              for index, hit in enumerate(hits or [], start=1)}
    removed: list[dict] = []
    cleaned = text
    for match in reversed(list(MARKER.finditer(text))):
        index = int(match.group(1))
        before = text[: match.start()]
        body = bodies.get(index)
        reason = ""
        if body is None:
            reason = "رقم مش موجود في المصادر"
        else:
            quotes = QUOTE.findall(before)
            if quotes:
                if not _found_in(quotes[-1], body):
                    reason = "النص المقتبس مش في المقطع"
            elif not _run_found(before, body):
                reason = "مفيش نص مطابق للمقطع قبل الرقم"
        if reason:
            removed.append({"marker": match.group(0), "index": index, "reason": reason})
            cleaned = cleaned[: match.start()] + cleaned[match.end():]
    if not removed:
        return None
    cleaned = re.sub(r"\s+([.،؛])", r"\1", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned).strip()
    return {
        "text": cleaned,
        "removed": removed,
        "note": "شطبت استشهاد مش متأكد منه: " + " · ".join(
            f"{item['marker']} ({item['reason']})" for item in removed),
    }


# --- الأرقام -----------------------------------------------------------
#
# الموديل بيحط رقم من دمّه («رواه البخاري ١٢٣»، «٤ ركعات»، «سنة ١٤٤٠») والرقم
# مابيبانش غلط في الكلام. القاعدة: رقم في الرد مايعدّيش إلا لو موجود في
# المقاطع اللي الرد اتبنى عليها.

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
NUMBER_TOKEN = re.compile(r"[0-9٠-٩۰-۹]{1,6}")

# كلمات الأعداد اللي بتتقال في الفقه بدل الأرقام. مش بنلمس «الأول/الثالث»
# لأنها ترتيب مش عدد.
NUMBER_WORDS = {
    "واحد": 1, "واحدة": 1, "اثنين": 2, "اثنتين": 2, "اثنان": 2, "اثنتان": 2,
    "ثلاث": 3, "ثلاثة": 3, "أربع": 4, "أربعة": 4, "خمس": 5, "خمسة": 5,
    "ست": 6, "ستة": 6, "سبع": 7, "سبعة": 7, "ثمان": 8, "ثمانية": 8,
    "تسع": 9, "تسعة": 9, "عشر": 10, "عشرة": 10,
}
WORD_TOKEN = re.compile(
    r"(?<![\u0621-\u064a])(?:%s)(?![\u0621-\u064a])" % "|".join(
        sorted(NUMBER_WORDS, key=len, reverse=True)))

MAX_STRIKE_SENTENCE = 300


def _digits_only(text: str) -> str:
    return str(text or "").translate(ARABIC_DIGITS)


def _number_key(token: str) -> str:
    """مفتاح المقارنة: الأرقام تتوحّد، والكلمات تتحول لرقم."""
    token = token.strip()
    if token in NUMBER_WORDS:
        return str(NUMBER_WORDS[token])
    digits = _digits_only(token)
    if digits.isdigit():
        return str(int(digits))
    return token


def _numbers_in(text: str) -> set[str]:
    found = set()
    digits = _digits_only(text)
    for token in DECIMAL_TOKEN.findall(digits):
        found.add(token)
        found.add(str(int(float(token)))) if token.replace(".", "").isdigit() else None
    for token in NUMBER_TOKEN.findall(digits):
        if token.strip():
            found.add(str(int(token)))
    for token in WORD_TOKEN.findall(str(text or "")):
        found.add(str(NUMBER_WORDS[token]))
    return found


def unsourced_numbers(reply: str, hits: list[dict]) -> list[dict]:
    """كل رقم في الرد مش موجود في أي مقطع — بترتيب ظهوره."""
    if not hits:
        # رد مبني على معرفة عامة مش على مقاطع: مفيش أصل نقيس عليه، فمفيش شطب.
        return []
    body = " ".join(str(hit.get("body") or "") for hit in hits or [])
    allowed = _numbers_in(body)
    # رقم الصفحة اللي المقطع جاي منها مصدر برضه: «كما في ص10» كانت بتتشطب
    # لأن رقم الصفحة مش مكتوب جوه نص المقطع.
    for hit in hits or []:
        page = hit.get("page")
        if page is not None and str(page).strip():
            allowed |= _numbers_in(str(page))
    out: list[dict] = []
    seen: set[str] = set()
    text = str(reply or "")
    # علامة الاستشهاد [1] مش رقم في الكلام: كانت بتتقري كرقم ١ وتشطب الجملة
    # اللي شايلة الاستشهاد، يعني الرد الموثّق بيفقد جملته الموثّقة.
    # بنحط مسافات بنفس الطول عشان مواضع الأرقام في النص تفضل صح.
    # (١٧ ديسمبر ٢٠٢٦ — ١٨ حالة من ٢٠٠٠٠ في شجرة الوالد.)
    text = re.sub(r"\[[0-9٠-٩۰-۹]{1,3}\]", lambda m: " " * len(m.group(0)), text)
    for match in re.finditer(r"[0-9٠-٩۰-۹]{1,6}|" + WORD_TOKEN.pattern, text):
        token = match.group(0)
        key = _number_key(token)
        if key in allowed or key in seen:
            continue
        seen.add(key)
        out.append({"token": token, "key": key, "at": match.start()})
    return out


PAGE_TOKEN = re.compile(r"(?:ص|صفحة|صفحات|الصفحة|الصفحه)\s*[:.]?\s*([0-9\u0660-\u0669\u06f0-\u06f9]{1,4})")


def unsourced_pages(reply: str, hits: list[dict],
                    question: str = "") -> list[dict]:
    """أرقام صفحات في الرد مش من المقاطع ولا من سؤال الطالب.

    (١٧ ديسمبر ٢٠٢٦ — «أنواع البلاغة» رد «الكتاب صفحات 57» من غير أي مقطع،
    و`verify_numbers` مابيمسكش حاجة لما مفيش مقاطع أصلًا.)
    """
    allowed = set()
    for hit in hits or []:
        page = hit.get("page")
        if page is None:
            continue
        digits = re.sub(r"\D", "", _digits_only(str(page)))
        if digits:
            allowed.add(str(int(digits)))
    for token in re.findall(r"[0-9\u0660-\u0669\u06f0-\u06f9]{1,4}",
                            str(question or "")):
        digits = re.sub(r"\D", "", _digits_only(token))
        if digits:
            allowed.add(str(int(digits)))
    out: list[dict] = []
    for match in PAGE_TOKEN.finditer(str(reply or "")):
        digits = re.sub(r"\D", "", _digits_only(match.group(1)))
        if not digits:
            continue
        page = int(digits)
        if str(page) in allowed:
            continue
        out.append({"text": match.group(0).strip(), "page": page,
                    "at": match.start()})
    return out


def verify_pages(reply: str, hits: list[dict],
                 question: str = "") -> dict | None:
    """بيشطب الجملة اللي بتدّي رقم صفحة مش من المقاطع."""
    text = str(reply or "")
    bad = unsourced_pages(text, hits, question)
    if not bad:
        return None
    kept: list[str] = []
    struck: list[dict] = []
    for sentence in _sentences(text):
        tokens = unsourced_pages(sentence, hits, question)
        if not tokens:
            kept.append(sentence)
            continue
        if len(sentence) <= MAX_STRIKE_SENTENCE:
            struck.append({"sentence": sentence.strip(),
                           "pages": [item["text"] for item in tokens]})
            continue
        trimmed = sentence
        for item in sorted(tokens, key=lambda t: t["at"], reverse=True):
            trimmed = trimmed[: item["at"]] + trimmed[item["at"] + len(item["text"]):]
        struck.append({"sentence": trimmed.strip(),
                       "pages": [item["text"] for item in tokens]})
        kept.append(trimmed)
    cleaned = re.sub(r"\s{2,}", " ", " ".join(kept)).strip()
    return {
        "text": cleaned,
        "struck": struck,
        "pages": [item["text"] for item in bad],
        "note": "شطبت صفحة مش في المصادر: " + " · ".join(
            "/".join(item["pages"]) for item in struck),
    }


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.؟!؛\n])\s+", str(text or ""))
    return [part for part in parts if part.strip()]


def verify_numbers(reply: str, hits: list[dict]) -> dict | None:
    """بيشطب الجملة اللي فيها رقم مالوش أصل في المقاطع.

    لو الجملة أطول من الحد، بيتشال الرقم نفسه وبس — عشان مانضيّعش كلام
    صحيح كتير عشان رقم واحد.
    """
    text = str(reply or "")
    bad = unsourced_numbers(text, hits)
    if not bad:
        return None
    bad_keys = {item["key"] for item in bad}
    struck: list[dict] = []
    kept: list[str] = []
    for sentence in _sentences(text):
        tokens = unsourced_numbers(sentence, hits)
        if not tokens:
            kept.append(sentence)
            continue
        if len(sentence) <= MAX_STRIKE_SENTENCE:
            struck.append({"sentence": sentence.strip(), "numbers": [t["token"] for t in tokens]})
            continue
        trimmed = sentence
        for token in sorted(tokens, key=lambda t: t["at"], reverse=True):
            trimmed = trimmed[: token["at"]] + trimmed[token["at"] + len(token["token"]):]
        struck.append({"sentence": trimmed.strip(), "numbers": [t["token"] for t in tokens]})
        kept.append(trimmed)
    cleaned = re.sub(r"\s{2,}", " ", " ".join(kept)).strip()
    return {
        "text": cleaned,
        "struck": struck,
        "numbers": [item["token"] for item in bad if item["key"] in bad_keys],
        "note": "شطبت جمل فيها أرقام مش في المصادر: " + " · ".join(
            "/".join(item["numbers"]) for item in struck),
    }


DECIMAL_TOKEN = re.compile(r"[0-9]{1,6}(?:\.[0-9]{1,6})?")


def tool_numbers_are_sourced(result: dict) -> list[str]:
    """أرقام نص الأداة لازم تكون موجودة في بيانات الأداة نفسها.

    الأداة بتبني نصها من رد الخدمة، فالنص والبيانات لازم يتطابقوا رقميًا.
    أي رقم في النص مش في البيانات = النص فيه رقم من دمّه (أو الأداة اتغيّرت
    من غير ما حد ياخد باله).
    """
    payload = {key: value for key, value in (result or {}).items() if key != "text"}
    allowed = _numbers_in(json.dumps(payload, ensure_ascii=False, default=str))
    text = _digits_only(str((result or {}).get("text") or ""))
    bad = []
    for token in DECIMAL_TOKEN.findall(text):
        if token not in allowed:
            bad.append(token)
    return bad


# --- الأرقام في مسار الصور -------------------------------------------
#
# صورة سؤال رياضة: الموديل بيوصف اللي شايفه وبيحسب. الأرقام المحسوبة مش
# مطلوب إنها تكون في الوصف، لكن أي رقم **بيقول إنه مكتوب في الصورة** لازم
# يكون موجود في وصف الرؤية. غير كده الصورة بتتحوّل لتخمين.

IMAGE_QUOTE_HINTS = ("مكتوب", "مكتوبة", "في الصورة", "الصورة فيها", "السؤال بيقول",
                     "السؤال يقول", "نص السؤال", "اللي مكتوب")


def _claims_quoting(sentence: str) -> bool:
    return any(hint in sentence for hint in IMAGE_QUOTE_HINTS)


def verify_image_numbers(answer: str, vision_text: str) -> dict | None:
    """بيشطب الجمل اللي بتقول «مكتوب في الصورة» ورقمها مش في وصف الرؤية."""
    text = str(answer or "")
    source = str(vision_text or "")
    if not text.strip() or not source.strip():
        return None
    allowed = _numbers_in(source)
    struck: list[dict] = []
    kept: list[str] = []
    # الشطر مش الجملة: «السؤال بيقول ٣٤ + ٢٨، والناتج ٦٢» الناتج محسوب مش مقتبس.
    for clause in re.split(r"(?<=[.؟!؛\n])\s+|\s*،\s*", text):
        clause = clause.strip()
        if not clause:
            continue
        if not _claims_quoting(clause):
            kept.append(clause)
            continue
        bad = [token for token in DECIMAL_TOKEN.findall(_digits_only(clause))
               if token not in allowed]
        if not bad:
            kept.append(clause)
            continue
        struck.append({"sentence": clause, "numbers": bad})
    if not struck:
        return None
    return {
        "text": re.sub(r"\s{2,}", " ", " ".join(kept)).strip(),
        "struck": struck,
        "numbers": [token for item in struck for token in item["numbers"]],
        "note": "شطبت جمل بتقول إن رقم مكتوب في الصورة وهو مش في اللي اتقرا منها.",
    }
