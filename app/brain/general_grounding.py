"""تأسيس الإجابة العامة من مصدر، مش من ذاكرة الموديل.

قاعدة الوالد (١٧ ديسمبر ٢٠٢٦): «المصدر هو اللي يقرر الحقيقة». سؤال معرفة
عامة (عاصمة، أكبر، عدد، مين، متى) لازم يتجاوب من نتيجة أداة/بحث، ولو مفيش
نتيجة نقول إننا مش قادرين نتأكد بدل ما نخمّن. «عاصمة البرازيل؟» ردّت
«براغايا» و«إيه أكبر محيط؟» ردّت «أطول محيط … محيط المحيط الهادي»: جمل
سليمة، سريعة، وغلط.
"""
from __future__ import annotations

import re

import asyncio

import re

# أسئلة وقائع: اللي بيتجاوب من مصدر بس.
FACTUAL_MARKERS = (
    # «بكام» و«سعر» أسئلة واقعة (سعر/تكلفة)، وكانوا بيسقطوا لما بقى المطابقة
    # على حدود الكلمة: «كام» جوّه «بكام» مش كلمة لوحدها. (١٩ ديسمبر ٢٠٢٦.)
    "بكام", "بكم", "سعر", "أسعار", "اسعار", "تكلفة",
    "عاصمة", "عاصمه", "مين ", "من هو", "من هي", "كام ", "كم ", "عدد ",
    "أكبر", "اكبر", "أصغر", "اصغر", "أطول", "اطول", "أعلى", "اعلى",
    "أعمق", "متى", "امتى", "فين ", "أين", "اين ", "سنة كام", "تاريخ",
    "ارتفاع", "مساحة", "تعداد", "منتخب", "رئيس", "ملك ", "مؤلف", "كاتب",
)

NOT_CONFIRMED = ("مش قادر أتأكد من المعلومة دي من مصدر موثوق دلوقتي — "
                 "مش هخمّن. جرّب تسألني بطريقة تانية أو حدد اللي بتقصده.")

INSTRUCTION = (
    "المعلومات دي جاية من مصدر خارجي، وهي المصدر الوحيد المسموح للسؤال ده:\n"
    "«{facts}»\n\n"
    "اكتب الإجابة من النص ده. ممنوع تجاوب من معرفتك العامة، وممنوع تضيف رقم "
    "أو اسم مش موجود في النص. النص موجود، فالإجابة لازم تطلع منه، وممنوع "
    "تكتب أي كلام عن مصدرك أو عن معرفتك. أول جملة لازم تحتوي نفس كلمة "
    "السؤال: لو السؤال «أكبر» ماتكتبش «أطول»، ولو «أعلى» ماتكتبش «أطول».")


TERMS = ("أكبر", "اكبر", "أطول", "اطول", "أعلى", "اعلى", "أصغر", "اصغر",
         "أعمق", "اعمق", "عدد", "كام", "كم ")


COMPARATIVES = ("أكبر", "اكبر", "أطول", "اطول", "أعلى", "اعلى", "أصغر",
                "اصغر", "أعمق", "اعمق", "أكثر", "اكثر", "أقل", "اقل")


def asked_comparative(question: str) -> str:
    """كلمة المقارنة في السؤال بس — «كام» و«عدد» مش مقارنة."""
    body = str(question or "")
    for term in COMPARATIVES:
        if term in body:
            return term.strip()
    return ""


def asked_term(question: str) -> str:
    """الكلمة اللي السؤال بيسأل بيها («أكبر» مش «أطول»)."""
    body = str(question or "")
    for term in TERMS:
        if term in body:
            return term.strip()
    return ""


def first_sentence(text: str) -> str:
    parts = [part.strip() for part in str(text or "").replace("\n", ".").split(".")]
    return next((part for part in parts if part), "")


def sentence_with(text: str, term: str) -> str:
    """أول جملة في النص فيها كلمة السؤال — إجابة مسنودة، مش تخمين."""
    parts = [part.strip() for part in str(text or "").replace("\n", ".").split(".")]
    for part in parts:
        if term in part:
            return part + "."
    return ""


LAST: dict = {}


STOP = ("ايه", "إيه", "ما", "ماذا", "هو", "هي", "في", "من", "على", "عن",
        "اللي", "ده", "دي", "العالم", "كام", "كم", "عدد", "مين", "اذكر")


DIACRITICS = re.compile("[\u064B-\u0652\u0670\u06D6-\u06ED\u0640]")


def _words(text: str) -> list[str]:
    # التشكيل بيتشال: نص المقالة فيه «كَنَدَا» فماكانش بيتطابق مع «كندا»،
    # وده اللي خلّى «عاصمة كندا؟» ترجع فاضية والمصدر فيه أوتاوا.
    # (١٧ ديسمبر ٢٠٢٦)
    body = DIACRITICS.sub("", str(text or ""))
    body = body.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    body = body.replace("ة", "ه").replace("ى", "ي")
    out = []
    for raw in body.replace("؟", " ").replace("،", " ").split():
        word = raw.strip(".,!:;()«»\"'")
        if len(word) < 3:
            continue
        if word in STOP or ("ال" + word) in STOP:
            continue
        out.append(word)
    return out


CLITICS = ("وال", "بال", "كال", "فال", "لل", "ال")


def _bare_word(word: str) -> str:
    """كلمة من غير أداة تعريف في أولها.

    «للبرازيل» و«البرازيل» و«برازيل» واحد. ممنوع lstrip بحروف: «البرازيل»
    بقت «رازيل» لأن الباء اتشالت مع اللام. (١٧ ديسمبر ٢٠٢٦)
    """
    body = str(word or "")
    for prefix in CLITICS:
        if body.startswith(prefix) and len(body) > len(prefix) + 2:
            body = body[len(prefix):]
            break
    # «المشترى» في المصدر و«المشتري» في الرد نفس الكلمة.
    return (body.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
                .replace("ى", "ي").replace("ة", "ه"))


def answer_fact(question: str, facts: str) -> str:
    """الجملة اللي بتجاوب السؤال من نص المصدر — استخراج، مش توليد.

    الجملة لازم تحتوي كلمة العلاقة اللي السؤال بيسأل بيها («عاصمة»، «أكبر»،
    «عدد»)، والاسم اللي بيسأل عنه لازم يكون في المستند. جملة «عاصمتها
    أوتاوا» مش فيها كلمة «كندا» والمقالة كلها فيها، فشرط وجود الاسم في نفس
    الجملة كان بيرمي الإجابة الصح. (١٧ ديسمبر ٢٠٢٦)
    """
    asked = [_bare_word(word) for word in _words(question)]
    if not asked:
        return ""
    # الجمل العربية بتفصل بفاصلة كمان، والنص بيطلع جملة واحدة طويلة فيها كل
    # حاجة فالمطابقة بتنجح على جملة مالهاش علاقة بالسؤال. بنفصل على . و؛ و،
    # وبنسقّف الطول. (١٧ ديسمبر ٢٠٢٦)
    raw = str(facts or "").replace("\n", " . ").replace(" — ", " . ")
    parts = re.split(r"[.؛]|\s،\s", raw)
    sentences = [part.strip() for part in parts if 12 <= len(part.strip()) <= 220]
    if not sentences:
        return ""
    relation = asked[0]
    entities = asked[1:]
    doc_words = set()
    for sentence in sentences:
        doc_words |= {_bare_word(word) for word in _words(sentence)}

    def stem(word: str) -> str:
        # «عاصمتها» = عاصمة + تها، و«محيطات» = محيط + ات.
        for suffix in ("تها", "هما", "هم", "ها", "ته", "ات", "ون", "ين", "ه", "ي"):
            if word.endswith(suffix) and len(word) - len(suffix) >= 3:
                return word[: -len(suffix)]
        return word

    def has(sentence_words, want: str) -> bool:
        target = stem(want)
        return any(stem(w) == target or w.startswith(want) or want.startswith(w)
                   for w in sentence_words)

    # الاسم لازم يكون في نفس الجملة: لما سمحنا بوجود الاسم في أي حتة من
    # المستند، «عاصمة كندا؟» خدت تعريف «العاصمة» العام و«عاصمة البرازيل؟»
    # خدت جملة عن المساحة. جملة مش بتسمّي المسؤول عنه = مش إجابة.
    # (١٧ ديسمبر ٢٠٢٦)
    if entities and not any(
            all(has({_bare_word(w) for w in _words(sentence)}, entity)
                for entity in entities)
            for sentence in sentences):
        return ""
    best = None
    for sentence in sentences:
        words = {_bare_word(word) for word in _words(sentence)}
        if not has(words, relation):
            continue
        score = sum(1 for entity in entities if has(words, entity)) + 1
        # سؤال عدد: جملة فيها رقم بتغلب جملة من غير رقم.
        if any(ch.isdigit() or ch in "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹" for ch in sentence):
            score += 1
        key = (score, -len(sentence))
        if best is None or key > best[0]:
            best = (key, sentence)
    if not best:
        return ""
    best = best[1]
    best = re.sub(r"^لقيت[^:]{0,80}:\s*", "", best.strip(" ."))
    return best + "."


def clauses(text: str) -> list[str]:
    """جمل/فقرات المصدر: فصل على . و؛ و«، » مع سقف طول."""
    raw = str(text or "").replace("\n", " . ").replace(" — ", " . ")
    parts = re.split(r"[.؛]|\s،\s", raw)
    return [part.strip() for part in parts if len(part.strip()) >= 8]


def _stem(word: str) -> str:
    for suffix in ("تها", "هما", "هم", "ها", "ته", "ات", "ون", "ين", "ه", "ي"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def _has(words, want: str) -> bool:
    target = _stem(_bare_word(want))
    return any(_stem(w) == target or w.startswith(target) or target.startswith(w)
               for w in words)


def status_for(claim: str, titles: list | None) -> str:
    """حالة الرد المسنود: «grounded_verified» لازم يكون معاها مصدر بالاسم.

    ١٧ ديسمبر ٢٠٢٦: خمس إجابات صحيحة عن عاصمة مصر طلعت
    `grounded_verified` ومعاها `sources: []`. الحالة اللي بتقول «اتفحص بمصدر»
    ومفيش مصدر تحتها بتبقى نفس عدم الأمانة اللي في استشهاد بصفحة غلط.
    """
    if not str(claim or "").strip():
        return "not_confirmed"
    if titles:
        return "grounded_verified"
    return "answered_unsourced"


def prefer_source_sentence(question: str, answer: str, facts: str) -> str:
    """جملة المصدر اللي بتقول نفس الكلام، بدل صياغة موديل مكسورة.

    ١٧ ديسمبر ٢٠٢٦: «إيه أكبر كوكب؟» اتجاوب «أقرب كوكب لأكبر حجمًا هو
    المشتري» — الحقيقة صح والجملة مش جملة. المصدر بيقول «المشتري هو أكبر
    كوكب في المجموعة الشمسية»، ودي اللي المفروض تتعرض.
    """
    facts_text = str(facts or "").strip()
    if not facts_text:
        return ""
    asked = [_bare_word(word) for word in _words(question)]
    stop = {_bare_word(item) for item in STOP} | set(asked)
    answer_words = [_bare_word(w) for w in _words(answer)]
    nouns = [w for w in answer_words
             if len(w) >= 4 and w not in stop and w not in ("حجم", "حجما")]
    if not nouns:
        return ""
    relations = [w for w in asked if w and w not in stop]
    relation = relations[0] if relations else ""
    for part in str(facts_text).replace("\n", ".").split("."):
        sentence = part.strip()
        if not sentence:
            continue
        bare = " ".join(_bare_word(word) for word in _words(sentence))
        if relation and relation not in bare:
            continue
        if any(noun in bare for noun in nouns):
            return sentence + "."
    return ""


def verify_claim(question: str, answer: str, facts: str) -> str:
    """الجملة اللي في المصدر وبتأكد كلام الموديل، أو "" لو مش متأكد.

    الموديل بيكتب أحسن، بس ممكن يغلط في الاسم («براغايا»). الفحص: كلمة
    العلاقة («عاصمة») + كلمة من الإجابة لازم يكونوا في جملة واحدة من مصدر
    الاسم اللي السؤال بيقول عليه. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
    """
    asked = [_bare_word(word) for word in _words(question)]
    if not asked or not str(facts or "").strip():
        return ""
    # المصدر لازم يكون عن الحاجة اللي السؤال قالها. «عاصمة البرازيل؟» اتأكدت
    # بمقالة «برايا» — عاصمة الرأس الأخضر — لأن الفاحص بيسأل «الكلام ده في
    # المصدر؟» ومبيسألش «المصدر ده عن البرازيل؟». (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
    if not _source_mentions_subject(question, facts):
        return ""
    relation = asked[0]
    asked_set = set(asked)
    stop = {_bare_word(item) for item in STOP}
    answer_words = []
    for word in _words(answer):
        bare = _bare_word(word)
        if bare in asked_set or bare in stop or len(bare) < 3:
            continue
        answer_words.append(bare)
    # الأرقام: الإجابة بيكتبها الموديل «١٠٠»، والمصدر بيكتب «100». المقارنة
    # بالحروف بس كانت بتفشل، فسؤال «الماء يغلي عند كام درجة؟» كان بيرجّع
    # «مش قادر أتأكد» والمصدر فيه الرقم. (١٧ ديسمبر ٢٠٢٦)
    numbers = _numbers_of(answer)
    if not answer_words and not numbers:
        return ""
    wants_number = any(marker in _norm_ar(question)
                       for marker in ("كام", "كم ", "قد ايه", "كميه"))
    for clause in clauses(facts):
        words = {_bare_word(word) for word in _words(clause)}
        if not _has(words, relation):
            continue
        # سؤال «كام» بيتجاوب برقم: جملة من غير رقم مش إجابة، حتى لو فيها
        # كلمة من الرد. (١٧ ديسمبر ٢٠٢٦ — «الماء يغلي» اتأكد بجملة عن
        # الديوتريوم مالهاش دعوة بالسؤال.)
        if wants_number and not _numbers_of(clause):
            continue
        if wants_number and numbers:
            # سؤال كمية برقم في الإجابة: المطابقة بالرقم بس. المطابقة بالكلمة
            # قبل كده خلت «ماء البحر والمد والجزر» تتأكد كإجابة عن درجة الغليان.
            if any(number in _numbers_of(clause) for number in numbers):
                return clause
            continue
        if numbers and any(number in _numbers_of(clause) for number in numbers):
            return clause
        if answer_words and any(_has(words, word) for word in answer_words):
            return clause
    return ""


DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


NUMBER_WORDS = {"واحد": "1", "اثنان": "2", "اثنين": "2", "ثلاث": "3", "ثلاثة": "3",
                "اربع": "4", "أربع": "4", "خمس": "5", "خمسة": "5",
                "ست": "6", "سته": "6", "سبع": "7", "سبعه": "7", "ثمان": "8",
                "ثماني": "8", "ثمانيه": "8", "تسع": "9", "تسعه": "9", "عشر": "10",
                "عشره": "10", "مئه": "100", "مائه": "100"}


def _numbers_of(text: str) -> list[str]:
    """الأرقام في النص: عربية أو إنجليزية أو مكتوبة بالحروف («سبع» = 7)."""
    body = str(text or "").translate(DIGITS)
    found = [num for num in re.findall(r"[0-9]+", body) if num]
    for word in _words(body):
        value = NUMBER_WORDS.get(_bare_word(word))
        if value:
            found.append(value)
    return found


def _asked_number_in(text: str, question: str) -> bool:
    """فيه رقم في جملة بتذكر موضوع السؤال؟ (مش أي رقم في أي ملخص)"""
    topic = {_bare_word(word) for word in _words(question)}
    topic = {word for word in topic
             if len(word) >= 3 and word not in {_bare_word(item) for item in STOP}}
    if not topic:
        return bool(_numbers_of(text))
    for sentence in re.split(r"[.!؟\n]", str(text or "")):
        words = {_bare_word(word) for word in _words(sentence)}
        if words & topic and _numbers_of(sentence):
            return True
    return False


_AR_LETTER = "\u0621-\u064A"


def _marker_hit(marker: str, body: str) -> bool:
    """كلمة كاملة، مش جزء من كلمة: «السلام عليكم» فيها «كم» جوّه «عليكم».

    (١٩ ديسمبر ٢٠٢٦ — «السلام عليكم» كان بيتحول لسؤال واقعة ويتبعت للبحث.)
    """
    core = marker.strip()
    if not core:
        return False
    pattern = (f"(?<![{_AR_LETTER}])" + re.escape(core) + f"(?![{_AR_LETTER}])")
    return re.search(pattern, body) is not None


def looks_factual(question: str) -> bool:
    """السؤال ده سؤال واقعة (بيتجاوب من مصدر) ولا سؤال نصيحة/شرح؟"""
    body = " " + str(question or "").strip() + " "
    body = body.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    return any(_marker_hit(marker.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا"),
                           body)
               for marker in FACTUAL_MARKERS)


def _clip(text: str, limit: int = 1200) -> str:
    body = " ".join(str(text or "").split())
    return body[:limit]


CAPITAL_WORDS = ("عاصمه", "عاصمة")


def _is_capital_question(question: str) -> bool:
    body = _norm_ar(question)
    return any(word in body for word in CAPITAL_WORDS)


def _norm_ar(text: str) -> str:
    body = DIACRITICS.sub("", str(text or ""))
    return (body.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
            .replace("ة", "ه").replace("ى", "ي"))


def _entities(question: str) -> list[str]:
    """الأسماء اللي السؤال بيسأل عنها: كلامه من غير كلمات السؤال."""
    asked = [_bare_word(word) for word in _words(question)]
    return [word for word in asked if word not in
            {_bare_word(stop) for stop in STOP}]


RELATION_WORDS = ("عاصمه", "عاصمة", "اكبر", "أكبر", "اصغر", "أصغر", "اطول", "أطول", "عدد", "كام", "كم")


def _source_mentions_subject(question: str, facts: str) -> bool:
    """كلمة الموضوع في السؤال لازم تكون في المصدر — وإلا المصدر مش عنه."""
    body = _norm_ar(facts)
    subject = [_bare_word(word) for word in _entities(question)
               if _bare_word(word) not in RELATION_WORDS
               and len(_bare_word(word)) >= 3]
    if not subject:
        return True
    return any(_norm_ar(word) in body for word in subject)


def _queries(question: str) -> list[str]:
    """صيغ استعلام قبل الحكم إن مفيش نتيجة.

    «إيه أكبر محيط في العالم؟» بيرجع صفر عناوين، ومفيش سبب منطقي: الويكي
    فيه مقالة المحيط. بنجرب الكلام المجرد، والاسم لوحده، ومرادف السؤال.
    (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
    """
    body = _norm_ar(question)
    out = [str(question or "").strip()]
    content = " ".join(_entities(question))
    if content and content not in out:
        out.append(content)
    nouns = [word for word in _entities(question)
             if word not in ("اكبر", "اطول", "اعلي", "اصغر", "اكثر", "اقل")]
    if nouns:
        out.append(" ".join(nouns))
    bare_nouns = [word for word in nouns if word not in ("عاصمه", "عاصمة")]
    if bare_nouns:
        out.append(" ".join(bare_nouns))
    if "اكبر" in body and nouns:
        out.append(" ".join(nouns) + " الأكبر")
    if "كبيسه" in body or "كبيسة" in str(question):
        out.append("سنة كبيسة")
    seen, uniq = set(), []
    for item in out:
        if item and item not in seen:
            seen.add(item)
            uniq.append(item)
    return uniq[:4]


async def _titles(question: str) -> list[str]:
    """عناوين المقالات المرشحة: بصيغ استعلام متعددة وبوابة صلة."""
    from app import tool_runner

    entities = [_bare_word(word) for word in _entities(question)]
    capital = _is_capital_question(question)
    for query in _queries(question):
        try:
            result = await tool_runner.run_read_tool("web.wikipedia",
                                                    {"query": _clip(query, 120)})
        except Exception:  # noqa: BLE001
            continue
        message = str(result.get("message") or "")
        if not result.get("ok") or ":" not in message:
            continue
        tail = message.split(":", 1)[1]
        kept = []
        for part in tail.split("·"):
            title = part.strip(" .")
            if not title:
                continue
            title_words = {_bare_word(word) for word in _words(title)}
            # سؤال عاصمة: اسم البلد لازم يكون في العنوان نفسه. مقالة
            # «عاصمة» العامة مش مصدر لعاصمة كندا. (١٧ ديسمبر ٢٠٢٦)
            if capital and entities and not any(
                    entity in title_words or entity in _norm_ar(title)
                    for entity in entities):
                continue
            want = set(entities)
            if want and not (want & title_words) and not any(
                    word in _norm_ar(title) for word in want):
                continue
            kept.append(title)
        if kept:
            LAST["query_used"] = query
            return kept[:3]
    return []


async def lookup(question: str) -> str:
    """نص مرشح للسؤال: مقاطع البحث (مكتوبة تجاوب السؤال) + مقدمات المقالات.

    مقدمات المقالات لوحدها مش كفاية: أول ٨٩٠ حرف من مقالة «كندا» مافيهمش
    أوتاوا. مقاطع البحث بتتكتب للإجابة على الاستعلام، فهي المصدر الأول.
    (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
    """
    from app import tool_runner

    pool = []
    LAST.clear()
    # سؤال كمية: استعلام العلاقة بيتبدأ بالتوازي مع باقي القراءات، مش بعدها.
    # (١٧ ديسمبر ٢٠٢٦ — «الماء يغلي» وصل ١٢ ثانية لما اتعملت بالترتيب.)
    quantity_task = (asyncio.create_task(_quantity_lookup(question))
                     if _is_quantity_question(question) else None)
    compare_task = (asyncio.create_task(_compare_lookup(question))
                    if _asks_comparative(question) else None)
    LAST["question"] = question
    titles = await _titles(question)
    LAST["titles"] = list(titles)
    # صفحة العنوان الأول بتتقرا بالتوازي مع مقدمات العنوانين: الاتنين شبكة،
    # وترتيبهم كان بيضيف ثانية كاملة على كل سؤال معرفة. (١٧ ديسمبر ٢٠٢٦)
    page_task = None
    # سؤال كمية: الصفحة الكاملة (١–٢ ميجا وبارس) هي أغلى خطوة في الدورة،
    # والرقم اللي بيسأل عنه (١٠٠°س، ٣٦٦ يوم) بيبقى في ملخص مقالة العلاقة.
    # فبنأجل الصفحة لحد ما نشوف الرقم ظهر ولا لأ. (١٧ ديسمبر ٢٠٢٦ — الماء
    # ٨.٥ ثانية على 4240a04، وأغلبها في الصفحة.)
    if titles and quantity_task is None:
        page_task = asyncio.create_task(_page_for(titles[0], question))

    for title in titles[:2]:
        try:
            result = await tool_runner.run_read_tool("web.wiki_summary",
                                                    {"title": title})
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(result, dict):
            continue
        text = _clip(result.get("message") or "", 2000)
        if result.get("ok") and len(text) >= 60 and "مفيش" not in text[:20]:
            pool.append(text)
    # المقدمة لوحدها مش كفاية: عاصمة كندا مش في أول ٩٠٠ حرف، و«٣٦٦» مش في
    # مقدمة مقالة السنة الكبيسة. بنقرأ أول عنوان كصفحة كاملة ونفحص عليه.
    # بنقرا العنوانين الأولين كصفحة كاملة مش الأول بس: «الماء يغلي» كان
    # بيدخل مقالة «ماء ثقيل» ومقالة «ماء» مقدمة بس، ونقطة الغليان في المقالة
    # الكاملة. (١٧ ديسمبر ٢٠٢٦)
    if page_task is not None:
        try:
            body = await page_task
        except Exception:  # noqa: BLE001
            body = ""
        if body:
            pool.append(body)
            LAST["page_text"] = LAST.get("page_text", 0) + len(body)
    # سؤال عاصمة: مقاطع البحث بتكتب «أوتاوا عاصمة كندا» بالحرف، والمقالة
    # ممكن تذكر العاصمة بعد أول ٤٠٠٠ حرف. (١٧ ديسمبر ٢٠٢٦)
    if _is_capital_question(question):
        entity = " ".join(word for word in _entities(question)
                          if word not in ("عاصمه", "عاصمة"))
        if entity:
            try:
                found = await tool_runner.run_read_tool(
                    "web.search", {"query": "عاصمة " + entity})
                if isinstance(found, dict) and found.get("ok"):
                    text = _clip(found.get("message") or "", 600)
                    if len(text) >= 40 and "مفيش" not in text[:20]:
                        pool.append(text)
                        LAST["capital_search"] = text[:80]
            except Exception:  # noqa: BLE001
                pass
    # سؤال كمية: الرقم اللي بيسأل عنه (درجة غليان، عدد أيام) نادرًا ما يبقى
    # في مقدمة مقالة الموضوع نفسه، لكنه موجود في مقالة العلاقة («نقطة
    # الغليان»، «سنة كبيسة»). بنسأل استعلام تاني بكلمة العلاقة ونجيب أول
    # عنوانين. (١٧ ديسمبر ٢٠٢٦ — الماء ١٠٠°، الكبيسة ٣٦٦.)
    if quantity_task is not None:
        quantity_parts: list = []
        try:
            quantity_parts = list(await quantity_task)
            pool.extend(quantity_parts)
        except Exception:  # noqa: BLE001
            pass
        # الرقم ماظهرش في جملة بتذكر موضوع السؤال؟ ساعتها بس بنقرا الصفحة
        # الكاملة. «أي رقم في أي ملخص» مش كفاية: «كام عدد قارات العالم؟»
        # بيجيب مقالة «إفريقيا» وملخصها مليان أرقام (مساحة وسكان) ومفيهوش
        # السبعة. (١٧ ديسمبر ٢٠٢٦ — قياس على 4240a04.)
        if (page_task is None and titles
                and not _asked_number_in(" ".join(quantity_parts), question)):
            try:
                body = await _page_for(titles[0], question)
            except Exception:  # noqa: BLE001
                body = ""
            if body:
                pool.append(body)
                LAST["page_text"] = LAST.get("page_text", 0) + len(body)
                LAST["page_late"] = True
        elif page_task is None:
            LAST["page_skipped"] = True
    if compare_task is not None:
        try:
            pool.extend(await compare_task)
        except Exception:  # noqa: BLE001
            pass
    LAST["pool_parts"] = len(pool)
    return _clip(" . ".join(pool), 4500)


QUANTITY_MARKERS = ("كام", "كم عدد", "كم يوم", "كم درجه", "عدد ايام", "درجة غليان", "نقطة الغليان")


def _is_quantity_question(question: str) -> bool:
    body = _norm_ar(question)
    return any(marker in body for marker in QUANTITY_MARKERS)


def _quantity_query(question: str) -> str:
    """كلمة الموضوع + كلمة العلاقة: «الماء نقطة الغليان»، «السنة الكبيسة»."""
    words = [_bare_word(word) for word in _words(question)]
    asked = {_bare_word(item) for item in STOP}
    content = [word for word in words if word not in asked and len(word) >= 3]
    if not content:
        return ""
    body = _norm_ar(question)
    if "غلي" in body:
        return content[0] + " نقطة الغليان"
    if "كبيس" in body:
        return "سنة كبيسة"
    return " ".join(content[:2])

async def capital_confirmed(question: str, answer: str) -> str:
    """سؤال عاصمة: مقالة المدينة نفسها لازم تقول إنها عاصمة البلد.

    مقالة «كندا» في الويكي مبتذكرش أوتاوا في أول ٢٤٠٠ حرف، فالفاحص كان
    بيرجّع «مش قادر أتأكد» ومصدر عاصمتها موجود. بنجيب مقالة المدينة اللي
    الموديل قالها ونتأكد من العلاقة فيها. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
    """
    if not _is_capital_question(question) or not str(answer or "").strip():
        return ""
    from app import tool_runner

    asked = {_bare_word(word) for word in _words(question)}
    stop = {_bare_word(item) for item in STOP}
    candidates = [word for word in _words(answer)
                  if _bare_word(word) not in asked and _bare_word(word) not in stop
                  and len(_bare_word(word)) >= 3]
    if not candidates:
        return ""
    city = candidates[-1]
    try:
        result = await tool_runner.run_read_tool("web.wiki_summary", {"title": city})
    except Exception:  # noqa: BLE001
        return ""
    text = _clip(result.get("message") or "", 1200)
    if not result.get("ok") or len(text) < 40:
        return ""
    body = _norm_ar(text)
    country = [_bare_word(word) for word in _words(question) if len(_bare_word(word)) >= 3]
    if not country:
        return ""
    if not any(_norm_ar(word) in body for word in country):
        return ""
    if "عاصم" not in body:
        return ""
    return text.split(".")[0].strip()

COMPARATIVES = ("اكبر", "أكبر", "اصغر", "أصغر", "اطول", "أطول", "اقدم", "أقدم", "اسرع", "أسرع")


def answer_from_source(question: str, facts: str) -> str:
    """جملة من المصدر بتجاوب السؤال، لما كلام الموديل مش مسنود.

    «أكبر كوكب في المجموعة الشمسية؟» الموديل بيرد «الزهرة» (غلط)، والفحص
    بيرفض — وده صح — لكن الطالب بياخد «مش قادر أتأكد» ومقالة المجموعة
    الشمسية فيها «المشتري أكبر الكواكب». بنجيب الجملة دي بالشروط: كلمة
    المقارنة + كلمة الموضوع + كلمة جديدة مش من السؤال. (١٧ ديسمبر ٢٠٢٦)
    """
    asked = {_bare_word(word) for word in _words(question)}
    stop = {_bare_word(item) for item in STOP}
    relations = [word for word in asked if word in COMPARATIVES]
    subject = [word for word in asked
               if word not in stop and word not in RELATION_WORDS
               and word not in COMPARATIVES and len(word) >= 3]
    if not relations or not subject:
        return ""
    for clause in clauses(facts):
        words = {_bare_word(word) for word in _words(clause)}
        if not any(_has(words, relation) for relation in relations):
            continue
        if not any(_has(words, item) for item in subject):
            continue
        # «أكبر من» مقارنة مش جواب: «اثنين من الأقمار أكبر حجماً من عطارد»
        # جملة صح ومش إجابة. الجواب بيقول «X أكبر Y».
        if "من" in str(clause).split():
            continue
        extra = [word for word in words
                 if word not in asked and word not in stop and len(word) >= 4]
        if not extra:
            continue
        return clause.strip()
    return ""

async def _quantity_lookup(question: str) -> list:
    """عنوان مقالة العلاقة («نقطة الغليان»، «سنة كبيسة») وملخصه."""
    from app import tool_runner

    query = _quantity_query(question)
    if not query:
        return []
    texts = []
    try:
        found = await tool_runner.run_read_tool("web.wikipedia",
                                                {"query": _clip(query, 90)})
        message = str((found or {}).get("message") or "")
        if not found.get("ok") or ":" not in message:
            return []
        titles = [part.strip(" .") for part in message.split(":", 1)[1].split("·")]
        for title in titles[:2]:
            if not title:
                continue
            summary = await tool_runner.run_read_tool("web.wiki_summary",
                                                      {"title": title})
            text = _clip((summary or {}).get("message") or "", 1200)
            if summary.get("ok") and len(text) >= 60:
                texts.append(text)
                LAST["quantity_title"] = title
    except Exception:  # noqa: BLE001
        return texts
    return texts

async def _page_for(title: str, question: str) -> str:
    """صفحة العنوان الأول كنص، بمقتطف حوالين السؤال."""
    from app import tool_runner

    try:
        url = "https://ar.wikipedia.org/wiki/" + str(title).replace(" ", "_")
        page = await tool_runner.run_read_tool("web.page_text",
                                              {"url": url, "focus": question})
    except Exception as error:  # noqa: BLE001
        # بلوك من الموقع ≠ مفيش مصدر. الفرق ده بيوفر ساعة تحقيق في الفاحص.
        if "source_blocked" in str(error):
            LAST["blocked"] = True
        return ""
    if not isinstance(page, dict) or not page.get("ok"):
        if "source_blocked" in str(page.get("message") or ""):
            LAST["blocked"] = True
        return ""
    body = _clip(page.get("message") or "", 4000)
    return body if len(body) >= 200 else ""

COMPARATIVES_Q = ("اكبر", "أكبر", "اصغر", "أصغر", "اطول", "أطول", "اقدم", "أقدم", "اسرع", "أسرع")


def _asks_comparative(question: str) -> bool:
    body = _norm_ar(question)
    return any(word in body for word in COMPARATIVES_Q)


async def _compare_lookup(question: str) -> list:
    """مقدمة مقالة الموضوع + كلمة المقارنة: «كوكب أكبر»."""
    from app import tool_runner

    asked = [_bare_word(word) for word in _words(question)]
    stop = {_bare_word(item) for item in STOP}
    subject = [word for word in asked if word not in stop
               and word not in RELATION_WORDS and len(word) >= 3]
    relation = [word for word in asked if word in COMPARATIVES_Q]
    if not subject or not relation:
        return []
    texts = []
    # صفحة الموضوع نفسه بمقتطف حوالين كلمة المقارنة: «المشترى هو أكبر كوكب
    # في المجموعة الشمسية» في مقالة «كوكب»، مش في مقدمة أول نتيجة بحث.
    page = await _page_for(subject[0], relation[0] + " " + subject[0])
    if page:
        texts.append(page)
        LAST["compare_page"] = subject[0]
    try:
        found = await tool_runner.run_read_tool(
            "web.wikipedia", {"query": _clip(subject[0] + " " + relation[0], 90)})
        message = str((found or {}).get("message") or "")
        if not found.get("ok") or ":" not in message:
            return []
        titles = [part.strip(" .") for part in message.split(":", 1)[1].split("·")]
        for title in titles[:2]:
            if not title:
                continue
            summary = await tool_runner.run_read_tool("web.wiki_summary",
                                                      {"title": title})
            text = _clip((summary or {}).get("message") or "", 1500)
            if summary.get("ok") and len(text) >= 60:
                texts.append(text)
                LAST["compare_title"] = title
    except Exception:  # noqa: BLE001
        return texts
    return texts

SUPERLATIVE_1 = re.compile(
    r"([\u0621-\u064A]{3,})\s+هو\s+(?:أكبر|اكبر|أصغر|اصغر|أطول|اطول)\s+([\u0621-\u064A]{3,})")
SUPERLATIVE_2 = re.compile(
    r"(?:أكبر|اكبر|أصغر|اصغر|أطول|اطول)\s+([\u0621-\u064A]{3,})[^.]{0,60}?"
    r"\s+هو\s+([\u0621-\u064A]{3,})")


def superlative_answer(question: str, facts: str) -> str:
    """جملة «X هو أكبر <موضوع>» من النص كله — من غير ويندو ولا ترتيب."""
    asked = {_bare_word(word) for word in _words(question)}
    stop = {_bare_word(item) for item in STOP}
    subject = [word for word in asked if word not in stop
               and word not in RELATION_WORDS and len(word) >= 3]
    if not subject:
        return ""
    for sentence in re.split(r"(?<=[.!؟])\s+", str(facts or "")):
        for pattern in (SUPERLATIVE_1, SUPERLATIVE_2):
            match = pattern.search(sentence)
            if not match:
                continue
            if pattern is SUPERLATIVE_1:
                name, found_subject = match.group(1), match.group(2)
            else:
                found_subject, name = match.group(1), match.group(2)
            if not any(_has({_bare_word(found_subject)}, item) for item in subject):
                continue
            if _bare_word(name) in asked:
                continue
            return sentence.strip()
    return ""

