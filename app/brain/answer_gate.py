"""بوابة الجواب: النص اللي بيطلع للطالب لازم يحتوي حاجة بتجاوب سؤاله.

المشكلة اللي البوابة دي اتولدت منها (١٧ ديسمبر ٢٠٢٦): جوابين طلعوا موسومين
`grounded_verified` و`done` ومفيهمش إجابة:
- «إيه أكبر كوكب في المجموعة الشمسية؟» → «اثنين من هذه الأقمار أكبر حجماً من
  الكوكب عطارد» — جملة حقيقية من صفحة حقيقية، ومالهاش علاقة بالتفضيل.
- «إيه عملة اليابان؟» → فقرة عن اليابان من غير أي عملة.
الاتنين جملة مجاورة للجواب، مش الجواب. البوابة بتفحص نوع السؤال، مش الجملة.
"""

from __future__ import annotations

import re

DIACRITICS = re.compile("[\u064B-\u0652\u0670\u06D6-\u06ED\u0640]")
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

STOP = {"ايه", "ما", "ماذا", "هو", "هي", "في", "من", "على", "عن", "اللي",
        "ده", "دي", "العالم", "كام", "كم", "عدد", "مين", "اذكر", "كلمه",
        "جمله", "اعراب", "إعراب", "معني", "معنى", "تعريف"}

SUPERLATIVES = ("اكبر", "اصغر", "اطول", "اقدم", "اسرع", "اقوي", "افقر", "اغني",
                "اقرب", "ابعد")
# «أكبر من» و«أكبر حجماً من» مقارنة بين اتنين، مش تفضيل على الكل.
COMPARATIVE = re.compile(r"(?:اكبر|اصغر|اطول|اقدم|اسرع)\s+\S*\s*من\b")

CURRENCY = ("ين", "دولار", "يورو", "جنيه", "ريال", "درهم", "دينار", "ليره",
            "ليرة", "فرنك", "روبيه", "روبية", "وون", "يوان", "روبل", "شيكل",
            "كرونه", "كرونة", "بيزو", "هلله", "هللة", "سنت", "قرش", "درهم",
            "JPY", "USD", "EUR", "EGP", "SAR", "AED", "GBP")


# كلمات الموضوع اللي بتقول عن إيه السؤال — الجواب لازم يحمل واحدة منها.
RELATIONS = ("عمله", "عاصمه", "عدد", "فرق", "معني", "تعريف", "اركان",
             "شروط", "اسباب", "نتايج", "انواع", "اقسام")


SUFFIXES = ("ية", "ات", "ين", "ون", "يه", "ي")


def bare_forms(word: str) -> set[str]:
    """صيغ الكلمة العربية اللي المفروض تتطابق: «الياباني» = «اليابان»."""
    body = _norm(word)
    forms = {body}
    if body.startswith("ال") and len(body) > 4:
        body = body[2:]
        forms.add(body)
    for suffix in SUFFIXES:
        if body.endswith(suffix) and len(body) - len(suffix) >= 3:
            forms.add(body[: -len(suffix)])
    return {form for form in forms if form}


def same_word(one: str, two: str) -> bool:
    """نفس الكلمة بعد التنضيف؟ أو واحدة بداية التانية من ٤ حروف."""
    for left in bare_forms(one):
        for right in bare_forms(two):
            if left == right:
                return True
            if len(left) >= 4 and len(right) >= 4 and (
                    left.startswith(right) or right.startswith(left)):
                return True
    return False


def _norm(text: str) -> str:
    body = DIACRITICS.sub("", str(text or "")).translate(AR_DIGITS)
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي")):
        body = body.replace(a, b)
    return re.sub(r"\s+", " ", body).strip()


def _cores(question: str) -> list[str]:
    words = [_norm(word).strip(".,!:;()«»\"'؟،") for word in _norm(question).split()]
    return [word for word in words if len(word) >= 3 and word not in STOP]


def _has_word(answer: str, token: str) -> bool:
    """الكلمة موجودة بأي صيغة عربية (ال + نِسبة + تاء مربوطة + ياء)."""
    for word in re.split(r"\W+", answer):
        if word and same_word(word, token):
            return True
    return False



VOWELS = "اويىهة"


def _skeleton(word: str) -> str:
    """هيكل الكلمة بدون حروف العلة: «كواكب» و«كوكب» = «ككب»."""
    body = _norm(word)
    if body.startswith("ال") and len(body) > 3:
        body = body[2:]
    out = []
    for ch in body:
        if ch in VOWELS or ch == " ":
            continue
        out.append(ch)
    return "".join(out)


def _clauses(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"[.،؛!؟\n]+", _norm(text)) if part.strip()]


SUPERLATIVE_WORDS = ("اكبر", "اصغر", "اطول", "اقدم", "اسرع", "اقوي", "افقر", "اغني",
                     "اقرب", "ابعد")
PRONOUN_SUPERLATIVE = re.compile(r"(?:اكبرها|اصغرها|اطولها|اقدمها|اسرعها)")


def _superlative_bound(question: str, answer: str) -> tuple[bool, str]:
    """التفضيل لازم يربط نفس الموضوع اللي السؤال بيسأل عنه."""
    head = re.search(r"(?:اكبر|اصغر|اطول|اقدم|اسرع|اقوي)\s+(\S+)", _norm(question))
    head_word = head.group(1).strip(".,!؟") if head else ""
    head_skeleton = _skeleton(head_word) if head_word else ""
    for clause in _clauses(answer):
        # «الكوكب الأكبر» — التفضيل بعد الموضوع، وده عربي سليم زي «أكبر كوكب».
        words = clause.split()
        marks = {_skeleton(mark) for mark in SUPERLATIVE_WORDS}
        for index, word in enumerate(words):
            if index and _skeleton(word) in marks \
                    and head_skeleton and _skeleton(words[index - 1]) == head_skeleton:
                return True, ""
        for mark in SUPERLATIVE_WORDS:
            spot = clause.find(mark + " ")
            if spot == -1:
                continue
            after = clause[spot + len(mark):].strip().split()
            if not after:
                continue
            if not head_skeleton:
                return True, ""
            if _skeleton(after[0]) == head_skeleton:
                return True, ""
    if PRONOUN_SUPERLATIVE.search(_norm(answer)) and head_skeleton:
        for word in re.split(r"\W+", _norm(answer)):
            if word and _skeleton(word) == head_skeleton:
                return True, ""
    return False, "التفضيل مش مربوط بموضوع السؤال"


CURRENCY_WORDS = ("ين", "دولار", "يورو", "جنيه", "ريال", "درهم", "دينار",
                  "ليره", "فرنك", "روبيه", "وون", "يوان", "روبل", "شيكل",
                  "كرونه", "بيزو", "هلله", "سنت", "قرش")


def _currency_bound(answer: str) -> bool:
    """العملة لازم تكون هي عملة البلد في نفس الجملة."""
    for clause in _clauses(answer):
        if "عمله" not in clause:
            continue
        if any(word in clause for word in CURRENCY_WORDS):
            return True
    return False


def refusal_for(reason: str) -> str:
    """الرفض اللي بيتعرض للطالب حسب سبب البوابة."""
    if "مصدر" in str(reason or ""):
        return UNVERIFIED
    return REFUSAL



STOP_ENTITY = {"هو", "هي", "هم", "فهو", "فهي", "وهو", "وهي", "ان", "من",
               "في", "على", "عن", "ما", "الذي", "التي", "ده", "دي"}


SUPERLATIVE_SKELETONS = {_skeleton(mark) for mark in SUPERLATIVE_WORDS}


def _is_superlative_word(word: str) -> bool:
    body = _norm(word)
    if body.startswith("ال") and len(body) > 3:
        body = body[2:]
    return _skeleton(body) in SUPERLATIVE_SKELETONS


def _entity_of(clause: str, head_skeleton: str) -> str:
    """مين اللي التفضيل مسند له في الجملة دي؟

    ١٧ ديسمبر ٢٠٢٦ — ١٨٠: «أكبر قارة في العالم هي آسيا» كان بيرجع «العالم»
    ككيان، لأن القاعدة القديمة كانت بتاخد الكلمة اللي قبل «هي». الاسم اللي بعد
    «هي/هو» هو الكيان، والكلمة اللي قبلها في الغالب ظرف أو نطاق.
    """
    words = [_norm(word) for word in clause.split()]
    # الاسم اللي بعد «هي/هو» الأول.
    for index, word in enumerate(words):
        if word not in ("هو", "هي", "فهو", "فهي", "وهو", "وهي"):
            continue
        for following in words[index + 1:]:
            if following in STOP_ENTITY or _is_superlative_word(following):
                continue
            return _skeleton(following)
    for word in words:
        if word in STOP_ENTITY or _is_superlative_word(word):
            continue
        if _skeleton(word) == head_skeleton:
            continue
        return _skeleton(word)
    return ""


def _supported_by_source(clause: str, head_skeleton: str, source: str,
                         mark: str = "") -> bool:
    """المصدر بيسند **نفس** التفضيل لنفس الاسم؟

    «أقرب كوكب هو المشتري» مش مدعوم بجملة بتقول «المشتري أكبر كوكب»: الاسم
    واحد والتفضيل مختلف. (١٧ ديسمبر ٢٠٢٦.)
    """
    entity = _entity_of(clause, head_skeleton)
    if not entity:
        return False
    for source_clause in _clauses(source):
        if not any(mark_word + " " in source_clause for mark_word in SUPERLATIVE_WORDS):
            continue
        if mark and (mark + " ") not in source_clause:
            continue
        if not any(_skeleton(word) == head_skeleton
                   for word in re.split(r"\W+", source_clause) if word):
            continue
        if any(_skeleton(word) == entity
               for word in re.split(r"\W+", source_clause) if word):
            return True
    return False


# عملة كل بلد — بيانات ثابتة، مش تخمين. البوابة كانت بترفض «الجنيه المصري»
# وتقبل «الليرة اليابانية» لأنها كانت بتسأل «فيه عملة؟» مش «العملة دي
# بتاعة البلد ده؟». (١٧ ديسمبر ٢٠٢٦ — قياس الحملة.)
CURRENCY_OF = {
    "اليابان": ("ين",), "مصر": ("جنيه",), "السعودية": ("ريال",),
    "الامارات": ("درهم",), "الكويت": ("دينار",), "قطر": ("ريال",),
    "امريكا": ("دولار",), "بريطانيا": ("جنيه", "استرليني"), "اوروبا": ("يورو",),
    "تركيا": ("ليره",), "الجزائر": ("دينار",), "المغرب": ("درهم",),
    "تونس": ("دينار",), "الاردن": ("دينار",), "لبنان": ("ليره",),
    "سوريا": ("ليره",), "العراق": ("دينار",), "السودان": ("جنيه",),
    "روسيا": ("روبل",), "الصين": ("يوان",), "الهند": ("روبيه",),
    "كوريا": ("وون",),
}


def _country_of(question: str) -> str:
    body = _norm(question)
    for country in CURRENCY_OF:
        if country in body:
            return country
    return ""


def _currency_matches_country(question: str, answer: str) -> bool:
    """العملة اللي في الجواب هي عملة البلد اللي في السؤال؟

    الجدول بيفتح مش بيقفل: بلد مش موجود فيه بيرجع للقاعدة القديمة (الجواب
    سمّى عملة — ده متفحوص قبل كده في gate)، ومابيترفضش عشان اسمه مش في
    قايمة من عشرين. بلد مش في الجدول مايخسرش إجابة صح. (١٧ ديسمبر ٢٠٢٦.)
    """
    country = _country_of(question)
    if not country:
        return True
    expected = CURRENCY_OF[country]
    body = _norm(answer)
    named = [word for word in CURRENCY_WORDS if word in body]
    if not named:
        return False
    return any(expected[0] in word for word in named)

# عاصمة كل بلد — نفس شروط جدول العملات: بيانات ثابتة، وبيفتح مش بيقفل.
# السبب إن العواصم تستاهل جدول والتعداد السكاني لأ: «الإسكندرية عاصمة مصر»
# أسوأ جملة ممكن التطبيق يقولها للطالب، ومفيش فحص مصدر هيمسكها، لأن الاسترجاع
# لازم يغلط بالطريقة دي بالظبط عشان تطلع. عشرين مدخل احتياطي رخيص.
# (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
CAPITAL_OF = {
    "مصر": "القاهره", "السعوديه": "الرياض", "اليابان": "طوكيو",
    "فرنسا": "باريس", "بريطانيا": "لندن", "امريكا": "واشنطن",
    "المانيا": "برلين", "ايطاليا": "روما", "اسبانيا": "مدريد",
    "روسيا": "موسكو", "الصين": "بكين", "الهند": "نيودلهي",
    "تركيا": "انقره", "العراق": "بغداد", "سوريا": "دمشق",
    "الاردن": "عمان", "لبنان": "بيروت", "الكويت": "الكويت",
    "قطر": "الدوحه", "الامارات": "ابوظبي", "المغرب": "الرباط",
    "تونس": "تونس", "ليبيا": "طرابلس", "السودان": "الخرطوم",
    "كندا": "اوتاوا", "البرازيل": "برازيليا", "استراليا": "كانبرا",
    "المكسيك": "مكسيكو سيتي", "اليونان": "اثينا", "هولندا": "امستردام",
    "السويد": "ستوكهولم", "النرويج": "اوسلو", "بولندا": "وارسو",
    "كينيا": "نيروبي", "نيجيريا": "ابوجا", "باكستان": "اسلام اباد",
    "اندونيسيا": "جاكرتا", "ماليزيا": "كوالالمبور", "ايران": "طهران",
    "افغانستان": "كابول", "اليمن": "صنعاء", "فلسطين": "القدس",
}

PRONOUNS = {"هي", "هو", "فهي", "فهو", "وهي", "وهو"}


def _capital_named(question: str, answer: str) -> tuple[bool, str]:
    """البلد اللي في السؤال — الجواب بينسب له عاصمته الصح؟

    البلد مش في الجدول: مافيش رأي، والقاعدة القديمة هي اللي بتحكم.
    """
    q = _norm(question)
    if "عاصم" not in q:
        return True, ""
    country = next((name for name in CAPITAL_OF if name in q), "")
    if not country:
        return True, ""
    capital = CAPITAL_OF[country]
    # «عاصمة كندا؟» -> «أوتاوا»: اسم المدينة لوحده جواب كامل.
    if len(_norm(answer).split()) <= 2 and _has_word(_norm(answer), capital):
        return True, ""
    capital_skeleton = _skeleton(capital)
    clauses = _clauses(answer)
    for index, clause in enumerate(clauses):
        if "عاصم" not in clause:
            continue
        # «كانبرا» في الجدول و«كانبيرا» في الجواب: نفس المدينة بحرف علة زايد،
        # والرفض بسبب الإملاء ضيّع إجابة صح على الخدمة الحية. (١٧ ديسمبر ٢٠٢٦.)
        if _has_word(clause, capital) or any(
                _skeleton(word) == capital_skeleton
                for word in clause.split() if word):
            return True, ""
        # «فهي عاصمة مصر» — الضمير بيرجع للجملة اللي قبلها.
        if index and any(word in PRONOUNS for word in clause.split()) \
                and _has_word(clauses[index - 1], capital):
            return True, ""
    return False, "عاصمة البلد اللي في السؤال مش المدينة اللي في الجواب"


# الصفة اللي السؤال بيسأل عنها، والكلمات اللي بتقول إن الجواب ردّ بيها.
# الصفة لازم تكون في الجملة اللي شايلة الجواب، مش أي حتة في النص: «اليابانية
# هي اللغة الرسمية في اليابان» فيها اليابان، والجواب المفروض عن العملة.
# (١٧ ديسمبر ٢٠٢٦ — الصفة الغلط = الإجابة عن سؤال تاني.)
ATTRIBUTE_WORDS = {
    "عمله": ("عمله",),
    "عاصمه": ("عاصم",),
    "لغه": ("لغه", "لغات", "يتحدث", "يتكلم"),
    "سكان": ("سكان", "نسمه"),
    "مساحه": ("مساحه", "مربع"),
    "قاره": ("قاره", "قارات"),
    "كوكبه": ("كوكب", "كواكب"),
}

STOP_ATTR = {"هو", "هي", "فهو", "فهي", "وهو", "وهي", "في", "من", "على",
             "عن", "ان", "ما", "الذي", "التي", "حيث", "بين", "كل", "لكن"}


def _governed_nouns(clause: str) -> list[str]:
    """الصفة اللي التفضيل واقع عليها في الجملة دي: «أكبر صحراء» -> صحراء."""
    words = clause.split()
    marks = {_skeleton(mark) for mark in SUPERLATIVE_WORDS}
    nouns = []
    for index, word in enumerate(words):
        if _skeleton(word) not in marks:
            continue
        for after in words[index + 1:]:
            if after not in STOP_ATTR:
                nouns.append(after)
                break
        for before in reversed(words[:index]):
            if before not in STOP_ATTR:
                nouns.append(before)
                break
    return nouns


def _attribute_carried(question: str, answer: str) -> tuple[bool, str]:
    """السؤال بيسأل عن صفة، والجواب بيرد بصفتها هي؟"""
    q = _norm(question)
    a = _norm(answer)
    asked = [key for key in ATTRIBUTE_WORDS if key in q]
    if not asked:
        return True, ""
    clauses = _clauses(a)
    # «عاصمة كندا؟» -> «أوتاوا»: جواب من كلمة واحدة مابيحملش صفة، ومش غلط.
    bare_entity = len(a.split()) <= 2
    head = re.search(r"(?:اكبر|اصغر|اطول|اقدم|اسرع|اقوي)\s+(\S+)", q)
    head_skeleton = _skeleton(head.group(1)) if head else ""
    for key in asked:
        words = ATTRIBUTE_WORDS[key]
        if not any(any(word in clause for word in words) for clause in clauses):
            if bare_entity:
                continue
            return False, "السؤال عن " + key + " والجواب مافيهوش " + key
        if not head_skeleton:
            continue
        # تفضيل: لازم يقع على نفس صفة السؤال، مش على صفة جنبها.
        if PRONOUN_SUPERLATIVE.search(a):
            continue
        matched = False
        for clause in clauses:
            if not any(mark in clause.split() or mark + " " in clause
                       for mark in SUPERLATIVE_WORDS):
                continue
            for noun in _governed_nouns(clause):
                if _skeleton(noun) == head_skeleton:
                    matched = True
        if not matched:
            return False, "التفضيل في الجواب واقع على صفة تانية غير " + key
    return True, ""


def gate(question: str, answer: str, source: str = "") -> tuple[bool, str]:
    """(ينفع يطلع؟، السبب)."""
    q = _norm(question)
    a = _norm(answer)
    if not a.strip():
        return False, "جواب فاضي"
    if any(mark in q for mark in SUPERLATIVES):
        # المقارنة لوحدها مش سبب رفض: «المشتري أكبر من الأرض، وهو أكبر
        # الكواكب» جملة سليمة. اللي بيقرر هو إسناد التفضيل للموضوع الصحيح
        # في المصدر، لكل جملة فيها تفضيل. (١٧ ديسمبر ٢٠٢٦ — بعد ما ١٢ من ٢٠
        # إجابة صح اترفضت وهي شايلة مصادرها.)
        if not any(mark in a for mark in SUPERLATIVES) and not PRONOUN_SUPERLATIVE.search(a):
            return False, "مفيش تفضيل في الجواب"
        noun = re.search(r"(?:اكبر|اصغر|اطول|اقدم|اسرع)\s+(\S+)", q)
        if noun:
            token = noun.group(1)
            # «الكواكب» و«كوكب» نفس الهيكل، و«أكبرها» بيرجّع للموضوع ده.
            found = _has_word(a, token) or any(
                _skeleton(word) == _skeleton(token)
                for word in re.split(r"\W+", a) if word)
            if not found:
                return False, "الجواب مابيذكرش الموضوع"
        bound, why = _superlative_bound(question, answer)
        if not bound:
            return False, why
        # جملة بتقول تفصيلين: واحد مدعوم وواحد مش مدعوم، ماتطلعش كاملة.
        if str(source or "").strip():
            head = re.search(r"(?:اكبر|اصغر|اطول|اقدم|اسرع|اقوي)\s+(\S+)", q)
            head_skeleton = _skeleton(head.group(1)) if head else ""
            for clause in _clauses(a):
                if not any(mark + " " in clause for mark in SUPERLATIVE_WORDS):
                    continue
                mark = next((m for m in SUPERLATIVE_WORDS if m + " " in clause), "")
                if not _supported_by_source(clause, head_skeleton, source, mark):
                    return False, "جملة فيها تفضيل مش مدعومة بالمصدر"
    ok, why = _capital_named(question, answer)
    if not ok:
        return False, why
    ok, why = _attribute_carried(question, answer)
    if not ok:
        return False, why
    # سؤال عاصمة: المقارنة بين مدينتين مش إثبات إن واحدة عاصمة.
    # «القاهرة أكبر من الإسكندرية، فهي عاصمة مصر». (١٧ ديسمبر ٢٠٢٦.)
    # ١٧ ديسمبر ٢٠٢٦ — اتشالت: الحملة قالت النص ده صح مش غلط. الجملة بتقول
    # الحقيقة (القاهرة عاصمة مصر)، و«فهي» ركيكة بس مش بتضلّل. البوابة بترفض
    # لما عندها سبب تشك، والقاعدة دي كانت بترفض لمجرد شكل الجملة.
    if "عمله" in q or "عمله " in q + " ":
        # «الين» فيها «ين»: العربية بتلزق السوابق، فالبحث هنا جزئي مش كلمة كاملة.
        # أكواد ISO (JPY) مالهاش مقابل في نص المصدر العربي، فمابنقارنهاش بيه.
        named = [word for word in CURRENCY
                 if _norm(word) in a and not word.isascii()]
        if not named:
            return False, "السؤال عن عملة والجواب مفيهوش عملة"
        # العملة لازم تكون مربوطة بالبلد في نفس الجملة، مش كلمة عابرة.
        if not _currency_bound(a):
            return False, "العملة مش مربوطة بالبلد في الجملة"
        # العملة لازم تكون عملة البلد اللي السؤال بيسأل عنه.
        if not _currency_matches_country(question, answer):
            return False, "العملة مش عملة البلد اللي في السؤال"
        if source:
            src = _norm(source)
            # المصدر نفسه بيسمّي عملة؟ ساعتها أي عملة في الجواب لازم تكون هي.
            # لو المصدر مالوش عملة خالص، مانقدرش نلزم الجواب بحاجة.
            if any(_norm(word) in src for word in CURRENCY):
                for word in named:
                    if _norm(word) not in src:
                        return False, "عملة مش موجودة في المصدر: " + word
    if re.search(r"(?:^|\s)(كام|كم|عدد)(?:\s|$)", q):
        if not re.search(r"[0-9]", a):
            return False, "السؤال عن عدد والجواب مفيهوش رقم"
    # القاعدة العامة تحت الفحوص دي كلها: الجواب لازم يحمل موضوع السؤال.
    # «اليابان دولة في شرق آسيا» فيها «اليابان» اللي في السؤال، وموضوع
    # السؤال هو «العملة» مش «اليابان». (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
    long_answer = len(a.split()) > 6
    if long_answer:
        relations = [word for word in _cores(question) if word in RELATIONS]
        if relations and not any(word in a for word in relations):
            return False, "الجواب مابيحملش موضوع السؤال (" + relations[0] + ")"
        cores = _cores(question)
        if cores and not any(_has_word(a, core) for core in cores):
            return False, "الجواب مابيذكرش موضوع السؤال"
    return True, ""

# جواب مش متحقق منه: الناقص هو المصدر، مش السؤال.
UNVERIFIED = ("مش قادر أتأكد من مصدر للجواب ده دلوقتي — مش معنى كده إن "
              "السؤال مالهوش جواب. جرّب تسأل تاني أو بص في كتابك.")

REFUSAL = ("مش قادر أتأكد إن اللي لقيته بيجاوب سؤالك بالظبط، فمش هبعته. "
           "جرّب تسألني بصيغة تانية أو حدد اللي بتقصده.")
