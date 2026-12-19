"""RAG في الشات: كيميت يجاوب من الكتاب الأول، ويقول لو مش لاقي."""

from __future__ import annotations

import os
import re

# ٤ مقاطع كانت بتضخّم الإدخال: الموديل بياخد آلاف التوكنز في الدور الواحد
# والحصة المجانية (١٠٬٠٠٠ نيورون/يوم) بتخلص في دورات قليلة. ٣ مقاطع +
# قصّ كل مقطع = نفس الاستشهاد بصفحته بأقل إدخال. (١٦ ديسمبر ٢٠٢٦)
DEFAULT_K = int(os.environ.get("KEMET_RAG_K", "3") or 3)
# أقصى طول للمقطع الواحد اللي بيدخل للموديل. الأصل إن الصفحة كاملة بتتحط،
# وده اللي كان بيوصل ٣٠٠٠+ حرف للمقطع.
SOURCE_MAX_CHARS = int(os.environ.get("KEMET_SOURCE_MAX_CHARS", "700") or 700)
MIN_RANK = 0.02
MIN_QUESTION_CHARS = 12

# كلام مجاملة: حتى لو فيه كلمتين، مش سؤال يتفتح له بحث.
_SMALL_TALK = ("ازيك", "عامل ايه", "عامله ايه", "اخبارك", "اخبار حضرتك",
               "صباح", "مساء", "شكرا", "تسلم", "تمام", "ماشي", "اهلا",
               "السلام عليكم", "سلام عليكم", "هاي", "تصبح على خير")


def enabled() -> bool:
    return os.environ.get("KEMET_CHAT_RAG", "1").strip().lower() not in (
        "0", "false", "off", "no")


def _looks_like_a_question(text: str) -> bool:
    body = str(text or "").strip()
    if not body or re.fullmatch(r"[\s\W_]+", body):
        return False
    if len(body) >= MIN_QUESTION_CHARS:
        return True
    # ١٨ ديسمبر ٢٠٢٦ — أرضية الطول كانت بتقفل الباب على أسئلة قصيرة سليمة:
    # «قانون أوم» ٩ حروف، فالسؤال عمره ما وصل للاسترجاع والكتاب فيه الجواب
    # في ص247. السؤال القصير سؤال لو فيه كلمتين محتوى على الأقل ومش مجاملة.
    low = _norm(body)
    if any(marker in low for marker in _SMALL_TALK):
        return False
    return len(_asked_cores(body)) >= 2


async def retrieve(session, question: str, k: int = DEFAULT_K,
                   timing=None) -> list[dict]:
    """مقاطع الكتاب الداخلية اللي تستاهل تبنى عليها إجابة."""
    if not enabled() or not _looks_like_a_question(question):
        from app.brain import turn_debug as _td

        _td.note(stage="skipped", enabled=enabled(),
                 looks=_looks_like_a_question(question), question=str(question)[:80])
        return []
    from app.brain import retrieval

    try:
        # نطلب أكتر من k: مقطع الكتاب ومقطع البنك بيتنافسوا على نفس المقاعد،
        # والسؤال المطابق في البنك كان بيقع بره أول ٣. (١٦ ديسمبر ٢٠٢٦)
        hits = await retrieval.search(session, question, max(k * 12, 40),
                                      include_internal=True, timing=timing)
    except Exception as exc:  # noqa: BLE001 — البحث الواقع مايكسرش الشات
        # نسجّل السبب: قبل كده كان بيرجع [] بهدوء ومش عارفين ليه.
        from app.brain import turn_debug as _td

        _td.note(stage="search_error",
                 error=type(exc).__name__ + ": " + str(exc)[:200],
                 question=str(question)[:80])
        return []
    from app.brain import internal_docs, turn_debug

    turn_debug.note(stage="search", raw=len(hits), question=str(question)[:80])
    # ١٩ ديسمبر ٢٠٢٦ — الكتب الكلاسيكية بتتقري من ملفات المستودع في الذاكرة،
    # مش من القاعدة: تحميلها في Postgres مالّى الـvolume ووقّع الخدمة.
    if any(marker in str(question) for marker in FIQH_MARKERS):
        try:
            from app.brain import classical_memory

            memory_hits = classical_memory.search(question, max(k, 3))
            if memory_hits:
                hits = list(hits) + memory_hits
                turn_debug.note(stage="classical_memory", kept=len(memory_hits),
                                first=[hit.get("doc_id") for hit in memory_hits[:3]])
        except Exception as exc:  # noqa: BLE001 — الذاكرة ما تكسرش الشات
            turn_debug.note(stage="classical_memory_error",
                            error=type(exc).__name__ + ": " + str(exc)[:120])
    kept = []
    for hit in hits:
        if float(hit.get("rank") or 0) < MIN_RANK:
            continue
        page = hit.get("page")
        confidence = internal_docs.confidence_for_page(int(page)) if page else None
        kept.append({**hit, "ocr_confidence": confidence})
    kept = matching_hits(question, kept)
    turn_debug.note(stage="filtered", raw=len(hits), kept=len(kept),
                    subject=subject_of(question), question=str(question)[:80],
                    # مين المقاطع اللي عدّت فعلًا: تسريب مادة تانية كان بيتخفي
                    # ورا رقم «kept» واحد. (١٩ ديسمبر ٢٠٢٦)
                    kept_subjects=[hit_subject(hit) for hit in kept[:6]],
                    kept_docs=[str(hit.get("doc_id") or "")[:40] for hit in kept[:6]])
    # السؤال المطابق حرفيًا في البنك ياخد الأول، وبعده مقطع الكتاب، وبعدهم الباقي.
    exact = [hit for hit in kept if same_question(question, hit)]
    rest = [hit for hit in kept if hit not in exact]
    return (exact + rest)[:k]


# مادة السؤال ← كلمات لازم تبان في المصدر. ١٦ ديسمبر ٢٠٢٦: سؤال إعراب
# رجع له مقطع «فقه شافعي» واستشهد بيه — استشهاد غلط أسوأ من مفيش مصدر.
SUBJECT_WORDS = {
    # ١٩ ديسمبر ٢٠٢٦: «الضمائر المتصلة والمنفصلة» و«المفعول به» أسئلة نحو،
    # وكانت بترجع مادة فاضية فماتروحش للكتب خالص (٠ من ٨٨ في القياس).
    "نحو": ("نحو", "إعراب", "اعراب", "أعرب", "اعرب", "فاعل", "مفعول", "مبتدأ",
            "خبر", "ضمير", "ضمائر", "متصلة", "منفصلة", "مجرور", "منصوب", "مرفوع",
            "مبني", "معرب", "حال", "تمييز", "بدل", "نعت", "عطف", "أسلوب", "جمع",
            "مثنى", "مفرد", "مصدر", "اسم فاعل", "اسم مفعول", "نائب فاعل"),
    "كيمياء": ("كيمياء", "كيميائ", "كيميائي", "عنصر", "تفاعل", "صيغة", "ذرة",
               "مركب", "مول", "أكسدة", "اكسدة", "حمض", "قاعدة", "روابط"),
    "رياضيات": ("رياضيات", "جبر", "هندسة", "معادلة", "كسر", "نسبة", "دالة",
                "دوال", "زوجية", "فردية", "لوغاريتم", "مصفوفة", "مثلثات",
                "نهاية", "اشتقاق", "تكامل", "احتمال", "مشتقة", "تفاضل",
                "مساحة", "حجم", "محيط", "زاوية", "متجه", "إحصاء", "متوسط"),
    "فيزياء": ("فيزياء", "سرعة", "قوة", "طاقة", "كهرب", "نيوتن", "تسارع",
              "أوم", "اوم", "مقاومة", "جهد", "شدة التيار", "عدسة", "بندول",
              "عجلة", "شغل", "قدرة", "ضغط", "موجة", "مجال", "تيار", "جهد"),
    "أحياء": ("أحياء", "خلية", "نبات", "حيوان", "ميتوكوندريا", "تنفس",
             "بناء ضوئي", "وراثة", "جين", "إنزيم", "انزيم", "دم"),
    # ١٨ ديسمبر ٢٠٢٦ — «أنواع الصخور» ماكانتش بتتصنّف مادة، فمقاطع من كتاب
    # أحياء عدّت واتقتبست جملة عن تكوين الصخر. جغرافيا هي مادتها في المنهج.
    "جغرافيا": ("جغرافيا", "مناخ", "تضاريس", "صخور", "صخر", "بركان",
                "زلازل", "زلزال", "معادن", "خرائط", "سكان", "رياح", "أمطار"),
    "بلاغة": ("بلاغة", "بلاغي", "استعارة", "تشبيه", "كناية", "مجاز", "بديع",
             "جناس", "سجع", "طباق"),
    # «قصة» مش هنا: «إيه قصة جبريل في الفيلم» سؤال فيلم، والكلمة كلمة كاملة
    # برضه مش دليل مادة. (١٧ ديسمبر ٢٠٢٦)
    "أدب": ("أدب", "نثر", "شعر", "قصيدة", "مقالة", "رواية", "مسرح"),
    "إنجليزي": ("إنجليزي", "انجليزي", "translate", "english", "ترجم", "ترجمه", "ترجملي"),
    "فقه": ("فقه", "صلاة", "صيام", "صوم", "زكاة", "حج", "ميراث", "طلاق", "عصبة", "وضوء"),
    "حديث": ("حديث", "سند", "رواية"),
    # «آية» اتشالت: بعد التطبيع بتبقى «ايه»، وكل سؤال عامي بينتهي بـ«ايه»
    # كان بيتصنّف تفسير — «الشفا يعني ايه» رد «مش لاقي ده في كتب تفسير».
    # «الآية» بس، مش «آية»: «آية» بتتطابق مع «ايه» المصرية، و«الآية»
    # بتتوحّد لـ«الايه» فتفضل تفسير. (١٧ ديسمبر ٢٠٢٦ — طلب الوالد.)
    "تفسير": ("تفسير", "آيات", "الآية", "الايه", "سورة", "قرآن"),
}


def _norm(text: str) -> str:
    """توحيد الهمزات والألف والتاء عشان المطابقة ما تفوّتش «أعرب» ضد «اعراب»."""
    # التطويل (ـ) بيتشال: «بـتوجيه» كان بيطلع كلمة مختلفة عن «توجيه».
    body = str(text or "").lower().replace("\u0640", "")
    # التشكيل بيتشال: صفحات الكتب الممسوحة مليانة حركات، والكلمة المشكّلة كانت
    # بتحسب «مش عربية» فترفض الجملة كلها. (١٦ ديسمبر ٢٠٢٦)
    body = re.sub(r"[\u064B-\u0652\u0670\u06D6-\u06ED]", "", body)
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")):
        body = body.replace(a, b)
    return body


_CLITICS = ("وال", "بال", "كال", "فال", "لل", "ال")


def _subject_tokens(question: str) -> set[str]:
    """كلمات السؤال كاملة، وكل صيغة تعريف ممكنة منها."""
    body = _norm(question)
    out: set[str] = set()
    for raw in body.split():
        word = raw.strip("؟?.,!:؛،«»()")
        if not word:
            continue
        out.add(word)
        for clitic in _CLITICS:
            if word.startswith(clitic) and len(word) > len(clitic) + 1:
                out.add(word[len(clitic):])
    return out


def _subject_word_in(word: str, tokens: set[str]) -> bool:
    """كلمة المادة لازم تكون كلمة كاملة، مش جوه كلمة أطول.

    «فاعل» جوه «التفاعل» صنّفت سؤال كيمياء نحو، و«سرعة» جوه «بسرعة» صنّفت
    «ابعت الرسالة دي بسرعة» فيزياء، و«دم» جوه «دمياط» صنّفت سؤال مطعم
    أحياء. الحرف الواحد (ب، ل، ك) مش بيتشال: اللي بيفضل بعده ممكن يكون حال
    مش مصدر. (١٧ ديسمبر ٢٠٢٦ — ٢٦ حالة من ٤٨ غلط.)
    """
    return _norm(word) in tokens


# قواعد الإنجليزي: كلمات نحوية لاتينية صريحة. مش أي كلمة إنجليزي —
# «سعر Lenovo IdeaPad» مش سؤال قواعد. (١٩ ديسمبر ٢٠٢٦.)
ENGLISH_GRAMMAR_TERMS = (
    "who", "whom", "whose", "which", "tense", "past", "present", "future",
    "perfect", "continuous", "verb", "noun", "adjective", "adverb",
    "preposition", "pronoun", "clause", "phrase", "grammar", "passive",
    "active", "modal", "conditional", "article", "conjunction",
)


def _english_grammar(question: str) -> bool:
    words = {w.lower() for w in re.findall(r"[A-Za-z]{2,}", str(question or ""))}
    return bool(words & set(ENGLISH_GRAMMAR_TERMS))


def subject_of(question: str) -> str:
    tokens = _subject_tokens(question)
    if _english_grammar(question):
        return "إنجليزي"
    if not tokens:
        return ""
    for subject, words in SUBJECT_WORDS.items():
        if any(_subject_word_in(word, tokens) for word in words):
            return subject
    return ""


# علامات إن السؤال فقهي فعلًا، حتى لو مادته مش في القاموس.
# ١٦ ديسمبر ٢٠٢٦: «الواقي الذكري يمنع الحمل لأنه:» (أحياء) مالقاش مادة،
# فالمقاطع عدّت من غير فلتر ورجع له نص «الاقناع» — استشهاد فقهي في سؤال أحياء.
FIQH_MARKERS = (
    "فقه", "صلاة", "صيام", "صوم", "زكاة", "حج", "ميراث", "طلاق", "عصبة", "وضوء",
    # موضوعات منهج تالتة ثانوي فعلًا: النكاح وملحقاته والفرائض والوصايا.
    "نكاح", "رضاع", "صداق", "مهر", "خلع", "ظهار", "إيلاء", "رجعة", "عدة",
    "نفقة", "حضانة", "وصية", "وقف", "أيمان", "نذور", "فرائض", "تعصيب",
    "حكم", "يجوز", "حلال", "حرام", "فتوى", "عبادة", "مبطلات", "كفارة", "نكاح",
    "زواج", "حيض", "نفاس", "أضحية", "وقف", "وصية", "عقيقة", "يمين", "حلف",
    "إحرام", "محظورات", "مذهب", "إجماع", "تشريع",
)


FIQH_SOURCES = (
    "فقه", "الاقناع", "الإقناع", "المرشد", "الوجيز", "شافعي", "حنفي", "مالكي",
    "حنبلي", "أبي شجاع", "شرح", "فتح المعين", "منهاج",
)


def _is_curriculum(hit: dict) -> bool:
    doc_id = str(hit.get("doc_id") or "")
    return doc_id.startswith("curriculum:") or doc_id.startswith("curriculum-text:")


def _is_book_text(hit: dict) -> bool:
    """نص صفحة من كتاب المنهج (مش بنك أسئلة ومش فهرس)."""
    return str(hit.get("doc_id") or "").startswith("book-text:")


# كتب شرعية: مقطع منها مايدخلش سؤال مادته مش معروفة. (source_name في الداتا
# فاضي، فالمفتاح من doc_id: book-text:<book>_<page>_<leaf>.)
SHARIA_BOOK_PREFIXES = (
    "fiqh_", "tafsir_", "hadith_", "tawhid_", "mirath_", "sira_",
    "tajwid_", "usul_", "aqida_",
)


def _is_sharia_book(hit: dict) -> bool:
    key = str(hit.get("doc_id") or "").split(":")[-1]
    return key.startswith(SHARIA_BOOK_PREFIXES)

# مادة الكتاب من مفتاح الـdoc_id. صفوف book-text اسم الكتاب فيها في heading
# وsource_name فاضي، ففلتر المادة القديم ماكانش بيشوفها خالص.
BOOK_SUBJECTS = {
    "fiqh": "فقه", "mirath": "فرائض", "hadith": "حديث", "tafsir": "تفسير",
    "tawhid": "توحيد", "aqida": "توحيد", "sira": "سيرة", "tajwid": "تجويد",
    "usul": "أصول الفقه", "nahw": "نحو", "sarf": "صرف", "balagha": "بلاغة",
    "adab": "أدب", "mutalaa": "مطالعة", "insha": "إنشاء",
    "chem": "كيمياء", "bio": "أحياء", "geog": "جغرافيا", "wz": "علوم", "phy": "فيزياء",
    "math": "رياضيات", "en": "إنجليزي",
}
SHARIA_FAMILY = ("فقه", "فرائض", "حديث", "تفسير", "توحيد", "سيرة", "تجويد",
                 "أصول الفقه")
# مادة السؤال ← كتب المادة اللي يجوز الاستشهاد بيها. سؤال فقه مايستشهدش
# بتوحيد: «ما حكم الطلاق في المذهب؟» رجع صفحة من كتاب التوحيد عن مذهب أهل
# السنة في الكبيرة — استشهاد من كتاب غلط. (١٦ ديسمبر ٢٠٢٦)
SUBJECT_BOOKS = {
    "فقه": ("فقه", "فرائض"),
    "فرائض": ("فرائض", "فقه"),
    "حديث": ("حديث",),
    "تفسير": ("تفسير",),
    "توحيد": ("توحيد",),
    # المواد العلمية والأدبية: من غير الربط ده سؤال كيمياء كان بيستشهد بصفحة
    # أحياء وسؤال بلاغة بصفحة أحياء، لأن كتب وزارة كلها بتتجمع تحت «علوم».
    # (١٧ ديسمبر ٢٠٢٦ — قياس حي: ٣ استشهادات من مادة غلط في ١٢ سؤال.)
    "كيمياء": ("كيمياء",),
    "فيزياء": ("فيزياء",),
    "أحياء": ("أحياء",),
    "جغرافيا": ("جغرافيا",),
    "رياضيات": ("رياضيات",),
    "أدب": ("أدب", "مطالعة"),
    "بلاغة": ("بلاغة",),
    "نحو": ("نحو",),
    "صرف": ("صرف",),
    "إنجليزي": ("إنجليزي",),
}

# كتب وزارة (wz_*) كلها بتتجمع تحت مفتاح واحد، فالمادة الحقيقية بتيجي من
# التوكن اللي بعد wz_: wz_chemistry_… ← كيمياء. (١٧ ديسمبر ٢٠٢٦)
DOC_TOKENS = {
    "chemistry": "كيمياء", "chem": "كيمياء", "mendeleev": "كيمياء",
    "physics": "فيزياء", "phys": "فيزياء",
    "biology": "أحياء", "bio": "أحياء", "geog": "جغرافيا",
    "math": "رياضيات", "maths": "رياضيات", "algebra": "رياضيات",
    "geometry": "رياضيات",
    "adab": "أدب", "arabic": "أدب", "mutalaa": "مطالعة",
    "balagha": "بلاغة", "nahw": "نحو", "sarf": "صرف",
    "english": "إنجليزي", "en": "إنجليزي",
    "fiqh": "فقه", "mirath": "فرائض", "hadith": "حديث",
    "tafsir": "تفسير", "tawhid": "توحيد", "aqida": "توحيد",
}


def _book_key(hit: dict) -> str:
    """مفتاح الكتاب: fiqh_hanafi_fiqh_hanafi_3_1 ← fiqh."""
    key = str((hit or {}).get("doc_id") or "").split(":")[-1]
    key = re.sub(r"_\d+_\d+$", "", key)
    return key.split("_")[0]


def hit_title(hit: dict) -> str:
    """اسم الكتاب: source_name، ولو فاضي فالـheading."""
    return (str((hit or {}).get("source_name") or "").strip()
            or str((hit or {}).get("heading") or "").strip())


def hit_subject(hit: dict) -> str:
    """مادة المقطع. من مفتاح الكتاب الأول، وبعدها من اسمه."""
    raw = str((hit or {}).get("doc_id") or "").split(":")[-1].lower()
    for token in raw.split("_"):
        name = DOC_TOKENS.get(token)
        if name:
            return name
    subject = BOOK_SUBJECTS.get(_book_key(hit), "")
    if subject:
        return subject
    title = _norm(hit_title(hit))
    for name, words in SUBJECT_WORDS.items():
        if any(_norm(word) in title for word in words):
            return name
    return ""


# ---------------------------------------------------------------- بوابة الصلة
# ١٦ ديسمبر ٢٠٢٦: مقطع نص عن سؤال تاني في نفس البنك كان بيتقدّم كأنه مصدر،
# فالنموذج يجاوب بإجابة سؤال مختلف. القاعدة: المقطع مايتقدّمش إلا لو كلمات
# سؤال الطالب موجودة فيه بدرجة كافية، وإلا «مش لاقي ده في المنهج».
STOP_WORDS = frozenset((
    "على", "عن", "في", "من", "الى", "إلى", "ايه", "إيه", "ما", "ماذا", "لماذا",
    "هو", "هي", "هل", "ثم", "قد", "كان", "كانت", "هذا", "هذه", "ذلك", "التي",
    "الذي", "بين", "بعد", "قبل", "كل", "أي", "اي", "لا", "ما هي", "كيف",
))
MIN_COVERAGE = 0.6


def content_words(text: str) -> set[str]:
    body = _norm(text)
    words = {w for w in re.findall(r"[\w\u0621-\u064A]{3,}", body)}
    return {w for w in words if w not in STOP_WORDS}


EXPLAIN_WORDS = ("اشرحلي", "اشرح", "اشرحي", "وضحلي", "وضح", "وضّح", "فسرلي",
                 "فسر", "فسّر", "عرّف", "عرفني", "يعني ايه", "يعني إيه",
                 "ايه معنى", "إيه معنى", "ما معنى")


def _is_explain_request(question: str) -> bool:
    """الطالب طالب شرح مفهوم، مش إجابة سؤال بنك؟"""
    body = _norm(question)
    return any(word in body for word in EXPLAIN_WORDS)


def relevant_enough(question: str, hit: dict) -> bool:
    """هل نص المقطع فيه كلام سؤال الطالب فعلًا؟"""
    if is_index_only(hit):
        return True  # الفهرس بيتفلتر في مسار تاني (INDEX_ONLY_RULES)
    if not str(hit.get("doc_id") or "").startswith("curriculum-text:"):
        # كتب الفقه/التفسير نصها صفحات حقيقية والاسترجاع بيرتبها بنفسه،
        # وبوابة الكلمات بتغلط فيها (مبطلات الصيام ≠ يبطل الصوم). (١٦ ديسمبر)
        return True
    asked = content_words(question)
    if not asked:
        return True
    # مقطع بنك فيه سؤال: المطابقة على سؤال المقطع نفسه، مش على نصه كله.
    # (سؤال «سنة كام؟» كان بيعدّي على مقطع فيه اسم الشاعر + كلمة «عام».)
    if chunk_question(hit):
        if same_question(question, hit, threshold=0.6):
            return True
        # «اشرحلي الرابطة التساهمية» مش سؤال بنك: الطالب عايز المفهوم، والمقطع
        # اللي فيه المصطلح نفسه هو اللي يجيبه. من غير السطر ده كان المقطع
        # الوحيد اللي فيه «الرابطة التساهمية» بيترفض، والرد يوصل لـ«مش لاقي
        # نص الدرس ده في المنهج عندي» والموضوع موجود في الكتاب. (١٧ ديسمبر ٢٠٢٦)
        if _is_explain_request(question):
            have = content_words(str(hit.get("body") or "") + " "
                                 + str(hit.get("heading") or ""))
            return len(asked & have) / len(asked) >= MIN_COVERAGE
        return False
    have = content_words(str(hit.get("body") or "") + " " + str(hit.get("heading") or ""))
    return len(asked & have) / len(asked) >= MIN_COVERAGE


# ------------------------------------------------------- إجابة استخراجية
# ١٦ ديسمبر ٢٠٢٦: الغلط الأشهر في الـ٢٠ كان إن الرد جاوب سؤال تاني من نفس
# البنك (سأل «سنة كام؟» فردّ باسم الشاعر). القاعدة الجديدة: لو سؤال الطالب
# مطابق لسؤال موجود في المقطع، الرد هو نص المقطع حرفيًا + الصفحة، ومفيش
# توليد حر خالص.

_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _numbers(text: str) -> set:
    """الأرقام في النص (عربي أو إنجليزي) — «سنة كام» لازم يطابق سنة."""
    return set(re.findall(r"[0-9]{1,4}", str(text or "").translate(_AR_DIGITS)))


def chunk_question(hit: dict) -> str:
    """سؤال المقطع نفسه لو المقطع من بنك أسئلة.

    ١٧ ديسمبر ٢٠٢٦: البنك بيبدأ السطر بـ«سؤال:» من غير «ال»، والنمط كان
    بيدوّر على «السؤال:» بس — فالبنك كله (١٣٩١ مقطع في
    `data/sharia-bank-chunks.json`) كان بيرجع سؤال فاضي، و`same_question`
    مااشتغلتش ولا مرة، يعني مسار «سؤال موجود حرفيًا في البنك» كان ميت.
    """
    match = re.search(r"(?:ال)?سؤال\s*:\s*(.+)", str(hit.get("body") or ""))
    return match.group(1).strip() if match else ""


def same_question(question: str, hit: dict, threshold: float = 0.8) -> bool:
    """هل المقطع بيجاوب على السؤال ده بالتحديد مش سؤال قريب منه؟"""
    asked = content_words(question)
    theirs = content_words(chunk_question(hit))
    if not asked or not theirs:
        return False
    if not _numbers(question) <= (_numbers(chunk_question(hit)) | _numbers(str(hit.get("body") or ""))):
        return False
    # المطابقة **متكافئة**: كلمات السؤال لازم تكون في سؤال المقطع، وكلمات سؤال
    # المقطع لازم تكون في السؤال. الاتجاه الواحد كان بيقبل «أسماء بنت أبي بكر
    # لقبها؟» على مقطع سؤاله «من أم أسماء بنت أبي بكر التي قدمت عليها؟» —
    # فردّ باسم أمها. (١٦ ديسمبر ٢٠٢٦)
    shared = asked & theirs
    coverage_asked = len(shared) / float(len(asked))
    coverage_theirs = len(shared) / float(len(theirs))
    jaccard = len(shared) / float(len(asked | theirs))
    return min(coverage_asked, coverage_theirs) >= threshold and jaccard >= threshold * 0.75


def extractive_answer(question: str, hits: list) -> str:
    """رد جاهز من نص المقطع لما السؤال مطابق — من غير ما الموديل يكتب حرف."""
    # عتبة واحدة صارمة: تخفيفها لأسئلة الأسماء كان بيقبل «لقبها؟» على
    # مقطع سؤاله «من أم أسماء…؟». لو مفيش مقطع مطابق، الرد رفض صريح.
    threshold = 0.8
    # كل المقاطع مش أول ٣ بس: مقطع الكتاب بياخد الأولوية في الترتيب، فمقطع
    # البنك المطابق ممكن يبقى الرابع ومش هيوصله.
    for hit in hits:
        if not str(hit.get("doc_id") or "").startswith("curriculum-text:"):
            continue
        if not same_question(question, hit, threshold=threshold):
            continue
        body = str(hit.get("body") or "")
        answer = re.search(r"الإجابة\s*:\s*(.+)", body)
        if not answer:
            continue
        first = (answer.group(1).splitlines() or [""])[0].strip()
        if not first:
            continue
        lines = ["الإجابة: " + first]
        explain = re.search(r"الشرح\s*:\s*(.+)", body)
        if explain:
            lines.append(explain.group(1).splitlines()[0].strip())
        page = hit.get("page")
        name = str(hit.get("source_name") or "الكتاب")
        lines.append(f"[1] {name} · ص{page}")
        return "\n".join(lines)
    return ""


# ------------------------------------------------ اقتباس من نص الكتاب بلا موديل
# ١٦ ديسمبر ٢٠٢٦ — طلب أحمد: مسار كامل من غير موديل. لو مقطع الكتاب فيه جملة
# فيها كلام السؤال، الرد بيقتبسها حرفيًا بصفحتها واسم كتابها. مفيش توليد،
# فمستحيل يهلوس، وشغال حتى لو كل المزوّدين واقعين.
QUOTE_MIN_CHARS = 30
QUOTE_MAX_CHARS = 500
# جملة أطول من كده مش جملة: قاموس ملزوق أو جدول اتلزق. (١٧ ديسمبر ٢٠٢٦)
# عدد الكلمات اللي الاسم الرئيسي لازم يظهر فيها من أول الجملة.
HEAD_WINDOW = 8

QUOTE_MAX_SPAN_TOKENS = 80
# الكلمة اللي السؤال قايم عليها والكلمة المميزة لازم يبقوا جنب بعض، مش في
# نفس البلوك بس: «روما عاصمة الدولة الرومانية» و«مصر» بعد ٦٠ كلمة عدّى
# كاقتباس عن عاصمة مصر. (١٧ ديسمبر ٢٠٢٦ — قياس حي: «إيه عاصمة مصر؟».)
QUOTE_ANCHOR_WINDOW = 10
QUOTE_MIN_COVERAGE = 0.4
QUOTE_MIN_COVERAGE_SHORT = 0.5
# الجملة لازم تشترك في كلمة مميزة (٥ حروف أو أكتر)، مش في كلمات عامة بس.
# (١٦ ديسمبر ٢٠٢٦: «اشرح قانون فاراداي» اقتبس سطر بيذكر «القوة الدافعة
# الكهربية» بس، من غير «فاراداي» — حرفي ومش إجابة.)
QUOTE_MIN_DISTINCTIVE_LEN = 5

_AR_PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال", "و", "ف", "ب", "ك", "ل")


def _core(word: str) -> str:
    """جذر تقريبي: يشيل حرف جر + أداة تعريف اللي بيتزقّوا في أول الكلمة.

    ١٦ ديسمبر ٢٠٢٦: «بالحث» كانت بتطلع «الحث» و«الحث» بتطلع «حث» — كلمتين
    مختلفتين في المطابقة، فسؤال «ما المقصود بالحث…» ماكانش بيلاقي الجملة.
    """
    w = str(word or "")
    if len(w) > 4 and w[0] in "وفبكل":
        w = w[1:]
    if len(w) > 3 and w.startswith("ال"):
        w = w[2:]
    # طبقة نص PDF الوزارة بتخزّن «لا» كـ«ال» («الصلاة» ← «الصالة»، «الحالات»
    # ← «الحاالت»)، فبنوحّد الاتنين على الصيغة المخزّنة قبل المقارنة.
    return w.replace("لا", "ال")


def _tokens(text: str) -> list[str]:
    return re.findall(r"[\w\u0621-\u064A]{3,}", _norm(text))


# أفعال الأمر مش محتوى: وجودها في السؤال بيخفّض التغطية ويفتح اقتباسات غلط.
_INSTRUCTION_VERBS = frozenset((
    "اشرح", "وضح", "اذكر", "اذك", "علل", "قارن", "فسر", "عدد", "اكتب",
    "احسب", "بين", "اكمل", "أكمل", "صحح", "عرف", "تكلم", "اذكرلي",
    # كلمات سؤال مش محتوى: «ما المقصود بـ…» مفتاحها الكلمة اللي بعدها.
    "مقصود", "معني", "معنى", "تعريف", "يعني", "الفرق", "المراد",
))


def _asked_cores(question: str) -> list[str]:
    out = []
    for word in _tokens(question):
        if word in STOP_WORDS:
            continue
        core = _core(word)
        if core in _INSTRUCTION_VERBS or word in _INSTRUCTION_VERBS:
            continue
        out.append(core)
    return out


# عنوان أو سطر مش جملة: بادئ بعنوان/رقم/نقطة، أو قصير بلا نهاية جملة.
_HEADING_START = (
    "الفصل", "الباب", "الوحدة", "الدرس", "الموضوع", "أهداف", "اهداف",
    "التدريبات", "التمارين", "أسئلة", "اسئلة", "تقويم", "ملخص", "مقدمة",
)
_SENTENCE_END = re.compile(r"[.!\u061F?\u061B:]$")


def _looks_like_heading(line: str) -> bool:
    body = line.strip()
    if not body:
        return False
    if re.match(r"^[\d\u0660-\u0669\-*\u2022(]", body):
        return True
    if any(body.startswith(word) for word in _HEADING_START):
        return True
    return len(body) < 25 and not _SENTENCE_END.search(body)


def _join_lines(body: str) -> list[str]:
    """تلزيق أسطر OCR المقطوعة: السطر اللي مش منتهي بجملة بيكمّل اللي بعده.

    ١٦ ديسمبر ٢٠٢٦ — ملاحظة أحمد: مشكلة الممسوح في النص نفسه، مش في المطابقة.
    فواصل الأسطر جوه الجملة كانت بتقطّعها لقطع مش جمل.
    """
    merged: list[str] = []
    for line in str(body or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if merged and not _SENTENCE_END.search(merged[-1]) and not _looks_like_heading(line):
            merged[-1] = merged[-1].rstrip("-–—\u0640 ").rstrip() + " " + line
        else:
            merged.append(line)
    return merged
# سطر من بنك أسئلة: علامات الاختيار أو صيغة السؤال جوه السطر، مش في أوله.
_OPTION_MARK = re.compile(r"\(\s*[\u0621-\u064A]\s*\)")
_EXAM_LINE_MARKERS = ("أى مما", "أي مما", "اى مما", "اي مما",
                      "الاختيار الصحيح", "اختر الإجابة")


def _sentence_spans(body: str) -> list[str]:
    parts: list[str] = []
    for line in _join_lines(body):
        # مابنقسموش عند «:» — «الرضاع لغة: المص، وشرعا: …» جملة تعريف واحدة،
        # والتقسيم عند النقطتين كان بيقطعها لقطعتين قصيرتين فتضيع.
        parts.extend(p for p in re.split(r"(?<=[.!\u061F?\u061B])\s+", line) if p.strip())
    return [p.strip() for p in parts if len(p.strip()) >= QUOTE_MIN_CHARS]


# جودة الاقتباس: ماينفعش نقتبس سؤال ولا نص OCR مقطّع ونسميه إجابة.
# ١٦ ديسمبر ٢٠٢٦: أول اقتباس حقيقي ردّ بقائمة أسئلة الصفحة، والتاني بردغة OCR
# («| 0 06 10 00601 /112 …»). الاتنين حرفيين، ومش إجابة.
QUOTE_MIN_ARABIC_RATIO = 0.8
QUOTE_MIN_ARABIC_RATIO_NEAREST = 0.7
_QUESTION_OPENERS = (
    "ما ", "ماذا", "كيف", "لماذا", "اذكر", "علل", "وضح", "قارن", "احسب", "اكتب",
    "عدد", "اذك", "بين ", "فسر", "أكمل", "اكمل", "صحح", "السؤال",
    # سطور التمارين في الكتب: «*- إذا أمر تيار… استنتج المعادلة…» كانت بتعدّي
    # كأنها جملة تعريفية. (١٦ ديسمبر ٢٠٢٦)
    "استنتج", "اختر", "ضع ", "أكمل", "صل ", "اكتب ", "رتب", "حدد",
)


def _arabic_ratio(sentence: str) -> float:
    """نسبة الكلمات العربية السليمة — بتميّز جملة الكتاب عن ردغة OCR.

    ١٦ ديسمبر ٢٠٢٦: نص صفحة رياضيات فيه «| 0 06 10 00601 /112» كان بيعدّي.
    """
    words = [w for w in str(sentence or "").split() if w]
    if not words:
        return 0.0
    # الترقيم الملزوق («لغة:» و«المص،») كان بيخرّج كلمة عربية سليمة من العدّ،
    # فجملة تعريف نظيفة تترفض. (١٦ ديسمبر ٢٠٢٦)
    trim = "«»\"'()[]{}.,:;،؛؟!…-–—*"
    arabic = [w for w in words if re.fullmatch(r"[\u0621-\u064A]{2,}", w.strip(trim))]
    return len(arabic) / float(len(words))


def _is_question_span(sentence: str) -> bool:
    body = sentence.strip()
    if body.endswith(("؟", "?", "؛")):
        return True
    # ١٨ ديسمبر ٢٠٢٦ — سطر اختيارات من متعدد عدّى كاقتباس لما وسّعنا
    # المقاطع: «الانقسام الميوزى فقط (ب) الانقسام الميتوزى فقط (ج)…».
    # عالمة سطر الاختيارات: «(أ) (ب)» جوّه السطر، مش في أوله بس.
    if len(_OPTION_MARK.findall(body)) >= 2:
        return True
    if any(mark in body for mark in _EXAM_LINE_MARKERS):
        return True
    bare = body.lstrip("«\"'-–—\u061B *\u2022\u00B7. ").strip()
    return any(bare.startswith(opener) for opener in _QUESTION_OPENERS)


# كلمات شائعة في أي صفحة: مش كفاية لوحدها إنها تشترك مع السؤال.
GENERIC_WORDS = frozenset((
    "وقت", "ناس", "شيء", "شي", "امر", "حال", "يوم", "رجل", "كلام", "قول",
    "عمل", "طريق", "مكان", "نوع", "جزء", "عدد", "كثير", "قليل", "اول",
    "اخر", "ثاني", "ثالث", "رابع", "عام", "خاص", "مثل", "نفس", "غير",
))

# سطر الفهرس مش «أقرب نص». (١٦ ديسمبر ٢٠٢٦ — تقرير المقارنة: الصفحات الغلط
# من ٣/٥٠ لـ١٠/٥٠؛ العتبة دي + شرط كلمة واحدة + شرط إن الصفحة نفسها فيها
# الكلمة هي اللي بترجّع الرقم لصفر.)
NEAREST_MIN_CHARS = 48

_SECTION_MARKERS = ("باب", "كتاب", "فصل", "أحكام", "احكام", "أوجه", "اوجه",
                    "أقسام", "اقسام", "أركان", "اركان", "شروط", "مبطلات",
                    "سنن", "فرائض", "أنواع", "انواع", "حكم", "تعريف", "معنى")

_DEFINITION_MARKERS = (" هو ", " هي ", " يُعرف", " يعرف", " يعني ", " المقصود", " تعريف ")


def _definitional(sentence: str) -> bool:
    body = " " + str(sentence or "") + " "
    return any(marker in body for marker in _DEFINITION_MARKERS)


def _trim_junk(sentence: str) -> str:
    """قصّ الزوائد من طرفي الجملة: نقاط الترقيم ونقط القيادة في OCR."""
    words = str(sentence or "").split()

    def _has_arabic(word: str) -> bool:
        return bool(re.search(r"[\u0621-\u064A]", word))

    # بنرمي التوكنز اللي مالهاش حرف عربي خالص (ردغة OCR زي «EEEE» أو «|»)،
    # وبعدها بنقشّر الترقيم من طرفي أول وآخر كلمة. القص القديم كان بيرمي
    # الكلمة كلها لو الترقيم ملزوق فيها، فجملة تعريف زي «(((الرضاع لغًة: …»
    # كانت بتتشال من أولها لآخرها وتضيع. (١٦ ديسمبر ٢٠٢٦)
    while words and not _has_arabic(words[0]):
        words.pop(0)
    while words and not _has_arabic(words[-1]):
        words.pop()
    if words:
        words[0] = re.sub(r"^[^\u0621-\u064A]+", "", words[0])
        words[-1] = re.sub(r"[^\u0621-\u064A]+$", "", words[-1])
    return " ".join(words)


# كلمات الطلب مش موضوع: «إعراب» و«كلمة» و«جملة» بتقول إيه المطلوب، مش عن
# إيه السؤال. «إعراب كلمة الطالب…» كانت بتاخد «إعراب» كرأس، فأي فقرة نحو
# فيها «إعراب» تعدّي. (١٧ ديسمبر ٢٠٢٦ — قياس حي.)
REQUEST_WORDS = ("اعراب", "إعراب", "كلمه", "كلمة", "جمله", "جملة", "معني",
                 "معنى", "تعريف", "اشرح", "وضح")


I3RAB_REFUSAL = ("مش لاقي إعراب الكلمة دي في كتابك. اكتبلي الجملة كاملة "
                  "والكلمة المطلوبة، وأنا أدور تاني — ومش هألّف إعراب من دماغي.")


def is_i3rab_question(question: str) -> bool:
    body = _norm(question)
    return "اعراب" in body


def hits_carry_subject(question: str, hits: list) -> bool:
    """كلمة السؤال (اللي بيتطلب إعرابها) موجودة فعلاً في مقطع من كتبه؟"""
    asked = _asked_cores(question)
    head = _head_core(asked)
    if not head:
        return False
    for hit in (hits or []):
        if not _is_book_text(hit):
            continue
        cores = {_core(word) for word in _tokens(hit.get("body"))}
        if any(word == head or word.startswith(head) or head.startswith(word)
               for word in cores if len(word) >= 3):
            return True
    return False


# ---- إعراب: القاعدة من كتابه، والحكم من شكل الجملة --------------------
I3RAB_ROLE_QUERY = ("فاعل مرفوع مبتدأ خبر مفعول به منصوب مجرور الضمة "
                    "الفتحة الكسرة القاعدة")
I3RAB_ROLES = ("فاعل", "مبتدأ", "خبر", "مفعول", "نائب فاعل", "حال", "تمييز")
I3RAB_CASES = ("مرفوع", "منصوب", "مجرور", "مجزوم", "الضمه", "الضمّة",
               "الفتحه", "الفتحة", "الكسره", "الكسرة", "السكون")


def i3rab_query(question: str) -> str:
    """استعلام النحو: كلمات الدور والحالة + الكلمة المطلوبة إعرابها."""
    head = _head_core(_asked_cores(question))
    return (I3RAB_ROLE_QUERY + (" " + head if head else "")).strip()


def i3rab_rule(hits: list, question: str = "", role: str = ""):
    """أول جملة قاعدة نحوية (دور + حالة) من مقطع فيه «القاعدة:»."""
    for hit in (hits or []):
        body = str(hit.get("body") or "")
        doc = str(hit.get("doc_id") or "").lower()
        if "nahw" not in doc and "نحو" not in _norm(doc) and "قاعده" not in _norm(body):
            continue
        for sentence in re.split(r"(?<=[.؟!])\s+", body):
            piece = display_repair(_trim_junk(sentence))
            if len(piece) < 30 or not _quotable(piece):
                continue
            bare = _norm(piece)
            if not (any(item in bare for item in I3RAB_ROLES)
                    and any(case in bare for case in I3RAB_CASES)):
                continue
            if role and _norm(role) not in bare:
                continue
            if question:
                head = _head_core(_asked_cores(question))
                if head and not any(_core(word) == head for word in _tokens(piece)):
                    continue
            return piece.strip(), hit
    return "", None


# أفعال لازمة شائعة في أمثلة النحو المدرسي: الفعل + اسم معرّف بعدها = فاعل.
INTRANSITIVE_VERBS = ("جاء", "ذهب", "نجح", "سافر", "خرج", "وصل", "حضر",
                      "قام", "جلس", "نام", "رجع", "ابتسم", "وقف", "سقط",
                      "فاز", "غادر", "انصرف", "طار", "جرى", "سبح")


def i3rab_verdict(question: str) -> str:
    """حكم الإعراب من شكل الجملة — ضيّق عن قصد: فعل + اسم معرّف = فاعل."""
    body = _norm(question)
    for noise in ("اعراب", "كلمه", "جمله", "في", "ما", "هو", "هي", "ايه"):
        body = body.replace(noise, " ")
    words = [word for word in _tokens(body) if len(word) >= 2]
    # الكلمة المطلوبة بتتكرر: مرة في السؤال ومرة جوه الجملة
    if len(words) == 3 and words[0] == words[2]:
        words = words[1:]
    if len(words) != 2:
        return ""
    verb, noun = words
    if not noun.startswith("ال") or len(noun) < 4:
        return ""
    # الفعل لازم يكون لازم (مش متعدّي): «قرأت الكتاب» — الكتاب مفعول به.
    # حكم إعراب غلط بيتحفظ زي الحكم الشرعي الغلط، فالقايمة ضيّقة عن قصد
    # وأي فعل مش فيها بيرجع رفض. (١٧ ديسمبر ٢٠٢٦)
    if verb not in INTRANSITIVE_VERBS:
        return ""
    return (f"«{noun}» بعد فعل «{verb}»: فاعل مرفوع، وعلامة رفعه الضمة "
            f"الظاهرة على آخره.")


def _head_core(asked: list[str]) -> str:
    """أول كلمة في السؤال مش كلمة طلب؛ ولو كله طلب، أول كلمة."""
    for word in asked:
        if word not in REQUEST_WORDS:
            return word
    return asked[0] if asked else ""


def _subject_near_head(cores: list[str], head: str, others: set[str],
                       window: int) -> bool:
    """موضوع السؤال جنب الكلمة اللي السؤال قايم عليها؟

    القرب هو اللي بيقول إن الجملة عنهم. قاموس ملزوق فيه «روما عاصمة الدولة
    الرومانية» ثم «مصر» بعد ٢٤ كلمة مش جملة عن عاصمة مصر.
    (١٧ ديسمبر ٢٠٢٦ — قياس حي على «إيه عاصمة مصر؟».)
    """
    if not others:
        return True
    spots_head = [index for index, word in enumerate(cores) if word == head]
    spots_other = [index for index, word in enumerate(cores) if word in others]
    if not spots_head or not spots_other:
        return False
    return any(abs(one - two) <= window
               for one in spots_head for two in spots_other)


def _quotable(sentence: str, min_ratio: float | None = None) -> bool:
    if len(sentence) < QUOTE_MIN_CHARS:
        return False
    # جملة تالفة من المسح مش اقتباس. (١٧ ديسمبر ٢٠٢٦.)
    from app.brain import text_quality as _tq

    if not _tq.usable(sentence):
        return False
    if _is_question_span(sentence):
        return False
    if any(mark in sentence for mark in ("|", "\\")):
        return False
    limit = QUOTE_MIN_ARABIC_RATIO if min_ratio is None else min_ratio
    return _arabic_ratio(sentence) >= limit


_EXPLANATION_OPENERS = (
    "اشرح", "وضح", "فسر", "بين ", "علل", "تكلم عن", "تكلم", "ناقش", "حلل",
)


def _asks_for_explanation(question: str) -> bool:
    bare = _norm(question).strip()
    return any(bare.startswith(_norm(opener).strip()) for opener in _EXPLANATION_OPENERS)


# أسئلة التعريف: الجواب لازم جملة **بتعرّف** المصطلح، مش جملة بتمر عليه.
# ١٦ ديسمبر ٢٠٢٦: «ما معنى الوضوء؟» اقتبس «أو عدم إحكام وضوء، أو غسل» من
# صفحة عن الشهود — حرفي ومسنود ومش إجابة.
DEFINITION_ASK = ("ما معنى", "ما معني", "المقصود", "ما المقصود", "تعريف",
                  "ما تعريف", "عرف ", "عرّف", "يعني ايه", "إيه معنى",
                  "ايه معنى", "ما هو معنى",
                  # ١٨ ديسمبر ٢٠٢٦ — «ما هي»/«ما هو» ماكانوش في القايمة، فشرط
                  # التعريف ماشتغلش على أشهر صيغة سؤال عند الطالب: «ما هي
                  # الخلية؟» اقتبس جملة عن التبرعم لأن البوابة ماسألتش أصلًا.
                  "ما هي", "ما هو", "ايه هي", "ايه هو", "إيه هي", "إيه هو",
                  "هو ايه", "هي ايه", "هو إيه", "هي إيه")


def _asks_for_definition(question: str) -> bool:
    bare = _norm(question)
    return any(_norm(marker) in bare for marker in DEFINITION_ASK)


# على النص المطبَّع (ة←ه، بلا تشكيل): «الرضاع لغة: …» ← «لغه».
_DEFINITION_AFTER = re.compile(
    r"^\s*(?:هو|هي|:|\-|—|لغه|شرعا|اصطلاحا|في اللغه|في الشرع)")
_DEFINITION_BEFORE = re.compile(
    r"(?:تعريف|معنى|المقصود\s*ب|المراد\s*ب)\s*$")


def _defines(sentence: str, cores: list[str]) -> bool:
    """هل الجملة بتعرّف المصطلح نفسه؟

    الصيغ المقبولة: «الرضاع لغة: …»، «تعريف النكاح: …»، «الطلاق هو …»،
    «المقصود بالزكاة …». جملة زي «يعرف النكاح لغة وشرعا» (أهداف الدرس) أو
    «أو عدم إحكام وضوء» (ذكر عابر) مش تعريف، ومابتدخلش.
    """
    body = _norm(sentence)
    # سطور الأهداف/الخطة فيها «يعرف المقصود بالرضاع» — علامة تعريف بالشكل،
    # ومش تعريف. (١٦ ديسمبر ٢٠٢٦)
    if "يتوقع من الطالب" in body or body.startswith("الاهداف"):
        return False
    # سطور التمارين/المناقشة فيها «المراد بالرضاع» كسؤال — مش تعريف.
    if any(marker in body for marker in ("المناقشه", "التدريبات", "التمارين",
                                         "الاسئله", "تقويم", "سما المراد")):
        return False
    # سطر شعر/نقل مش تعريف، حتى لو فيه «شرعا» أو «المراد».
    if any(marker in body for marker in ("قال الشاعر", "قال تعالى", "رواه ")):
        return False
    if ":" not in body and not any(
            marker in body for marker in ("لغه", "شرعا", "اصطلاحا", "هو ", "هي ")):
        return False
    for core in cores:
        for form in _core_forms(core):
            # الحلقة كانت بتخلص و`term` بيتحسب من آخر صيغة بس، ولو الصيغ
            # فاضية كان بيرمي UnboundLocalError قبل أي فحص — يعني التعريف
            # الحقيقي كان بيضيع مع أول مصطلح ملوش صيغ. (١٧ ديسمبر ٢٠٢٦)
            term = r"(?:ال)?" + re.escape(form)
            # النقطتين لوحدها مش علامة تعريف: «حكم الرضاع:» عنوان، مش تعريف.
            if re.search(term + r"\s*(?:هو|هي|لغه\s*:|شرعا\s*:|اصطلاحا\s*:)", body):
                return True
            if re.search(r"(?:تعريف|معني|المقصود\s*ب|المراد\s*ب)\s*" + term, body):
                return True
            # «علم الميراث تعريفه: هو قواعد يعرف بها…» — التعريف بعد المصطلح.
            if re.search(term + r"\s*تعريف(?:ه|ها)?\s*:", body):
                return True
        for form in _core_forms(core):
            term = r"(?:ال)?" + re.escape(form)
            # «يعرف النكاح لغة وشرعا» بعد استبعاد سطور الأهداف: الصيغة
            # المعجمية اللي فيها لغه/شرعا بعد المصطلح.
            if re.search(term + r"\s*(?:لغه|شرعا|اصطلاحا)\s*(?:و|،)?\s*(?:شرعا|لغه)?\s*[:،]", body):
                return True
    return False


# نص العرض لازم يبقى مقروء: طبقة نص الوزارة بتحط التشكيل جوه الكلمة
# («الضُّمَواْلَجْمُع») وبتلزّق كلمتين («الضموالجمع»). تشكيل مبعتر بنشيله
# للعرض بس (مش بنغيّر حرف)، والكلمة الملزوقة بنرفض الصفحة بدلها.
_GLUE = re.compile(r".{2,}(?:وال|بال|كال|فال)[\u0621-\u064A]{2,}")


def display_repair(sentence: str) -> str:
    """يشيل التشكيل والتطويل من نص العرض (مابيغيّرش أي حرف)."""
    return re.sub(r"[\u064b-\u0652\u0670\u0640]", "", str(sentence or ""))


def display_ok(sentence: str) -> bool:
    """هل النص المعروض مقروء، ولا فيه كلمة ملزوقة/مشوّشة؟"""
    body = display_repair(sentence)
    for token in body.split():
        token = token.strip("«».,:;،؛؟!()[]…-–—*")
        if len(token) > 14 or _GLUE.search(token):
            return False
    return True


def _book_label(hit: dict) -> str:
    name = str(hit.get("source_name") or "").strip()
    if name:
        return name
    heading = str(hit.get("heading") or "").strip()
    for cut in (" — الصف", " - الصف"):
        if cut in heading:
            heading = heading.split(cut)[0]
    return heading or "الكتاب"


# 18 Dec 2026 - the head noun is the LAST content word: in «شروط صحة الصلاة»
# the construct is about الصلاة, and «شروط صحة» are its modifiers. A passage
# about «شروط صحة المطلق» shares both modifiers and answers a different
# question. Ordinals are skipped: «قانون نيوتن الثاني» is about نيوتن.
_ORDINALS = ("اول", "أول", "اولي", "أولى", "ثاني", "ثانى", "ثالث", "رابع",
             "خامس", "سادس", "سابع", "ثامن", "تاسع", "عاشر", "اخير", "أخير",
             "الاول", "الثاني", "الثالث", "الرابع", "الخامس", "السادس",
             "السابع", "الثامن", "التاسع", "العاشر")


# حروف جر: الكلمة اللي بعدها مكمّل للكلمة اللي قبلها، مش موضوع السؤال.
# «الحث المتبادل بين ملفين متجاورين» موضوعه «الحث المتبادل» و«متجاورين» صفة،
# واشتراط الصفة في الجملة كان بيرمي اقتباسات صح. (١٨ ديسمبر ٢٠٢٦)
_PREPOSITIONS = ("بين", "في", "على", "عن", "من", "مع", "عند", "خلال",
                 "حول", "ضد", "خلال")


def head_subject(question: str) -> str:
    """آخر كلمة محتوى في السؤال — اللي السؤال قايم عليه فعلًا.

    لو السؤال فيه حرف جر، الموضوع هو اللي قبله: «الفرق بين الحمض والقاعدة»
    موضوعه «الفرق»، و«القاعدة» مكمّل. (١٨ ديسمبر ٢٠٢٦ — الاقتباس الصح عن
    «الحث المتبادل» كان بيرجع فاضي لأن آخر كلمة «متجاورين» مش في الجملة.)
    """
    cores = _asked_cores(question)
    if not cores:
        return ""
    toks = [_norm(word) for word in _tokens(question)]
    cut = len(toks)
    for index, tok in enumerate(toks):
        if tok in _PREPOSITIONS:
            cut = index
            break
    before = [core for core in cores
              if any(core == _core(word) for word in toks[:cut])]
    for core in reversed(before or cores):
        if core in _ORDINALS or len(core) < 3:
            continue
        return core
    return ""


def book_quote_answer(question: str, hits: list) -> str:
    """جملة من نص الكتاب فيها كلام السؤال، حرفيًا، بصفحتها واسم كتابها."""
    asked = _asked_cores(question)
    if not asked:
        return ""
    # الكلمة اللي السؤال قايم عليها = أول كلمة محتوى فيه. الجملة لازم تحتويها،
    # وإلا يبقى الاقتباس عن حاجة تانية. (١٦ ديسمبر ٢٠٢٦: «قانون فاراداي»
    # اقتبس سطر عن «القوة الدافعة الكهربية» من غير «قانون» ولا «فاراداي».)
    head = _head_core(asked)
    head_core = head_subject(question)
    asked_set = set(asked)
    wants_definition = _asks_for_definition(question)
    book_hits = [hit for hit in (hits or []) if _is_book_text(hit)]
    if not book_hits:
        return ""
    # الكلمة المميزة = أندر كلمة في السؤال موجودة فعلاً في المقاطع المسترجعة.
    # (١٦ ديسمبر ٢٠٢٦: «اشرح قانون فاراداي» اقتبس سطر عن «القوة الدافعة
    # الكهربية» من غير «فاراداي» — الكلمة اللي السؤال قايم عليها.)
    document_freq = {}
    hit_cores = []
    for hit in book_hits:
        cores = {_core(w) for w in _tokens(hit.get("body"))}
        hit_cores.append(cores)
        for word in asked_set:
            if word in cores:
                document_freq[word] = document_freq.get(word, 0) + 1
    if not document_freq:
        return ""
    anchor = min(document_freq, key=lambda w: (document_freq[w], -len(w)))
    best = None
    for hit, page_cores in zip(book_hits, hit_cores):
        if anchor not in page_cores:
            continue
        for raw_sentence in _sentence_spans(hit.get("body")):
            sentence = display_repair(_trim_junk(raw_sentence))
            if not _quotable(sentence) or not display_ok(sentence):
                continue
            cores = [_core(w) for w in _tokens(sentence)]
            if not cores:
                continue
            have = set(cores)
            shared = asked_set & have
            if head not in have or anchor not in have:
                continue
            # الاسم الرئيسي بتاع السؤال لازم يكون في الجملة، مش الصفات بس.
            if head_core and head_core not in have:
                continue
            # جملة قاموس ملزوق (٤٠٠+ حرف بلا نقطة) فيها الكلمتين على بعد
            # سطور = مش اقتباس عن السؤال. (١٧ ديسمبر ٢٠٢٦)
            if len(cores) > QUOTE_MAX_SPAN_TOKENS:
                continue
            if not _subject_near_head(cores, head, asked_set - {head},
                                      QUOTE_ANCHOR_WINDOW):
                continue
            coverage = len(shared) / float(len(asked_set))
            # سؤال من كلمتين («ما معنى محلول؟») مابيقدرش يشترك في أكتر من واحدة،
            # وعتبة عالية عليه كانت بتمنع أبسط صيغة سؤال طالب. (١٦ ديسمبر ٢٠٢٦)
            # سؤال من كلمة أو كلمتين لازم يتغطى كله: «عاصمة تركيا؟» كان
            # بيقتبس صفحة عن روما لمجرد إن فيها «عاصمة». (١٧ ديسمبر ٢٠٢٦ —
            # ٤ من ١٢ سؤال عام رجعوا باقتباس كتاب.)
            need = 1.0 if len(asked_set) <= 2 else QUOTE_MIN_COVERAGE
            if coverage < need:
                continue
            # سؤال تعريف: الجملة لازم تعرّف المصطلح، مش تمر عليه.
            if wants_definition and not _defines(sentence, asked):
                continue
            if not wants_definition and len(sentence) < NEAREST_MIN_CHARS:
                continue
            # تعادل في التغطية: جملة تعريف صريحة، وبعدها الأقصر.
            score = (coverage, 1 if _definitional(sentence) else 0, -len(sentence))
            if best is None or score > best[0]:
                best = (score, sentence, hit)
    if not best:
        return ""
    _, sentence, hit = best
    if len(sentence) > QUOTE_MAX_CHARS:
        sentence = sentence[:QUOTE_MAX_CHARS].rstrip() + " …"
    # سؤال «اشرح» مش سؤال تعريف: اقتباس سطر تمرين مايتقدّمش كأنه الجواب.
    # (١٦ ديسمبر ٢٠٢٦ — طلب أحمد.)
    if _asks_for_explanation(question) or not _asks_for_definition(question):
        head = f"أقرب نص من الكتاب · {_book_label(hit)} · ص{hit.get('page')}"
    else:
        head = f"من الكتاب · {_book_label(hit)} · ص{hit.get('page')}"
    quote = f"{head}:\n«{sentence}»"
    # الصفحة ضعيفة الثقة تتحذّر، ماتتشالش. (١٦ ديسمبر ٢٠٢٦: استبعادها كان
    # بيسقط إجابة صح على صفحة ٩٣ ثقتها ٦٦٪.)
    warning = warning_line([hit])
    return quote + ("\n" + warning if warning else "")


# كتب ممسوحة: قياس محلي على ٢٠ سؤال لكل مجموعة (١٦ ديسمبر ٢٠٢٦) طلع
# ١٢/٢٠ على wz_* مقابل ٢/٢٠ على المجموعة دي. النص نفسه مشوّش، فالاقتباس
# منها بيقلّ، وبنقولها للطالب بدل ما يفتكر إن مفيش جواب في الكتاب.
SCANNED_BOOK_PREFIXES = (
    "nahw_", "adab_", "balagha_", "sarf_", "fiqh_shafii_", "hadith_",
    "tafsir_", "tawhid_", "fiqh_hanafi_", "fiqh_maliki_", "mirath_",
    "mutalaa_",
)
SCANNED_NOTICE = ("الصفحة دي ممسوحة، ودقّة النص فيها أقل — "
                  "اللي جاي إجابة عامة مش اقتباس من الصفحة.")


def _core_forms(core: str) -> list[str]:
    """صيغ الجذر للمقارنة النصية: «طالق» (بعد توحيد لا←ال) و«طلاق» الأصلية.

    وكمان آخر الكلمة: رسالة صوتية بتحط ه/ة على كلمة ملهاش تاء مربوطة
    («الرضاعه» ← «الرضاع»)، والهمزة الأخيرة («الشفا» ← «الشفاء»).
    (١٧ ديسمبر ٢٠٢٦ — «الرضاعه يعني ايه» كان بيترفض والكتاب فيه التعريف.)
    """
    body = _norm(core)
    forms = [body]
    restored = body.replace("ال", "لا")
    if restored != body:
        forms.append(restored)
    for form in list(forms):
        if form.endswith(("ه", "ة")) and len(form) > 4:
            forms.append(form[:-1])
        if form.endswith("ء") and len(form) > 4:
            forms.append(form[:-1])
        elif form.endswith("ا") and len(form) > 4:
            forms.append(form + "ء")
    seen: list[str] = []
    for form in forms:
        if form and form not in seen:
            seen.append(form)
    return [form for form in seen if len(form) >= 3]


def _section_title(sentence: str, cores: set) -> bool:
    """أول الجملة عنوان موضوع فيه كلمة السؤال؟ («أوجه الطلاق: …»)"""
    body = _norm(sentence)
    markers = "|".join(_SECTION_MARKERS)
    for core in cores:
        for form in _core_forms(core):
            if re.search(r"(?:%s)\s+(?:ال)?%s\s*:" % (markers, re.escape(form)), body):
                return True
            if re.match(r"^(?:%s)\s+(?:ال)?" % markers, body) and form in body[:60]:
                return True
    return False


def nearest_allowed(question: str, hits: list[dict] | None = None) -> bool:
    """«أقرب نص» ممنوع على المسار الشرعي.

    قرار الوالد ١٧ ديسمبر ٢٠٢٦: «أقرب نص» تخمين لابس استشهاد، والتخمين في
    الفقه حكم. السؤال الشرعي إجابته جملة متحققة من الكتاب أو رفض، ومفيش
    طريق تالت. «إيه حكم الطلاق بالثلاثة؟» اتجاوب بصفحة ٧٣ من الفقه المالكي
    وهي عن الطلاق بالكتابة.
    """
    from app.brain import sharia_gate

    if sharia_gate.classify(question, hits).get("religious"):
        return False
    # مقطع من كتاب شرعي بلا subject: الاسم نفسه كفاية.
    sharia_books = ("fiqh", "hadith", "tafsir", "tawhid", "isla", "sharia",
                    "sira", "mirath", "usul")
    sharia_words = ("الفقه", "الحديث", "التفسير", "العقيدة", "التوحيد",
                    "السيرة", "الفرائض", "أصول الفقه", "العلوم الشرعية")
    for hit in (hits or []):
        key = str((hit or {}).get("doc_id") or "").lower()
        heading = str((hit or {}).get("heading") or "")
        if any(word in key for word in sharia_books):
            return False
        if any(word in heading for word in sharia_words):
            return False
    return True


QUOTE_WIDE_K = int(os.environ.get("KEMET_QUOTE_K", "10") or 10)


async def quote_with_wide_retry(session, question: str, hits: list,
                                timing=None) -> str:
    """اقتباس من أول المقاطع، ولو مفيش: استرجاع أوسع مرة واحدة بس.

    ١٨ ديسمبر ٢٠٢٦ — القياس: الجملة الصح لأسئلة زي «قانون أوم» بتقع بعد
    المقطع التالت، وأول ٣ مابطلعوش اقتباس. الاسترجاع الأوسع بيتدفع تمنه
    التيرن اللي ردّه النهاردة رفض، مش كل تيرن: لو الاقتباس طلع من الأول
    مافيش استرجاع تاني خالص.
    """
    quoted = book_quote_answer(question, hits)
    if quoted or not hits:
        return quoted
    wider = await retrieve(session, question, k=max(QUOTE_WIDE_K, len(hits) + 1),
                           timing=timing)
    if len(wider) <= len(hits):
        return ""
    return book_quote_answer(question, wider)


def nearest_quote(question: str, hits: list) -> str:
    """أقرب حاجة في الكتاب بأفضل جهد — لما الاقتباس الصارم يرفض.

    ١٦ ديسمبر ٢٠٢٦ — طلب أحمد بعد القياس: «تنبيه + إجابة من المقطع بأفضل جهد،
    مش رفض». الرفض مكانه لما مفيش أي مقطع. الفرق عن `book_quote_answer` إن
    الشرط هنا كلمة مشتركة واحدة بدل الكلمة اللي السؤال قايم عليها، والرد
    مكتوب عليه إنه مطابقة تقريبية.
    """
    asked = _asked_cores(question)
    if not asked:
        return ""
    asked_set = set(asked)
    head_core = head_subject(question)

    def _bare(word: str) -> str:
        # السوابق المتصلة بتخلي الكلمة نفسها مش متطابقة: «بالقاهرة» في السؤال
        # و«القاهرة» في الكتاب. (١٧ ديسمبر ٢٠٢٦)
        for prefix in ("وبال", "وكال", "بال", "وال", "كال", "فال", "لل", "ال",
                       "وب", "ول", "ب", "و", "ل", "ف", "ك"):
            if word.startswith(prefix) and len(word) - len(prefix) >= 3:
                return word[len(prefix):]
        return word

    def _hits_word(word: str, pool: set) -> bool:
        # جذور عربية بسيطة: «هرمون» ⊂ «هرمونات»، «خلايا» ⊂ «خلاياه».
        # المسار الصارم بيفضل على المطابقة الحرفية؛ ده مسار «أفضل جهد».
        if word in pool:
            return True
        bare = _bare(word)
        if bare != word and (bare in pool
                             or any(_bare(other) == bare for other in pool)):
            return True
        return any(len(word) >= 4 and len(other) >= 4
                   and (other.startswith(word) or word.startswith(other))
                   for other in pool)

    best = None
    wants_definition = _asks_for_definition(question)
    for hit in (hits or []):
        if not _is_book_text(hit):
            continue
        # الصفحة نفسها لازم تحتوي كلمة السؤال، وإلا يبقى استشهاد بصفحة غلط.
        page_cores = {_core(word) for word in _tokens(hit.get("body"))}
        if not any(_hits_word(word, page_cores) for word in asked_set):
            continue
        # 18 Dec 2026 - the question's head noun must be on the page, not only
        # its modifiers: «شروط صحة الصلاة» took a «شروط صحة المطلق» passage
        # because شروط and صحة were there and الصلاة was not.
        if head_core and not _hits_word(head_core, page_cores):
            continue
        page_cores = {_core(w) for w in _tokens(hit.get("body"))}
        if not any(_hits_word(word, page_cores) for word in asked_set):
            continue
        for raw_sentence in _sentence_spans(hit.get("body")):
            # مسار «أفضل جهد» بيقبل صفحة أنضف شوية (٠٫٧ بدل ٠٫٨) ويقص
            # الزوائد من الطرفين — الكتب الممسوحة جودتها أقل بطبيعتها.
            sentence = display_repair(_trim_junk(raw_sentence))
            if len(sentence) < NEAREST_MIN_CHARS:
                continue
            if not _quotable(sentence, min_ratio=QUOTE_MIN_ARABIC_RATIO_NEAREST):
                continue
            if not display_ok(sentence):
                continue
            cores = {_core(w) for w in _tokens(sentence)}
            shared = {word for word in asked_set if _hits_word(word, cores)}
            if not shared:
                continue
            # 18 Dec 2026 - check the sentence that is returned, not the page:
            # a page that mentions the word is not a sentence that answers the
            # question. «الفرق بين الحمض والقاعدة» returned a titration passage
            # from a page that says «قاعدة» somewhere else.
            if head_core and not _hits_word(head_core, cores):
                continue
            # 18 Dec 2026 - the head noun must open the sentence, not sit in a
            # trailing clause: «أركان الظهار: ... وشرطه: الإسلام» contains
            # «الإسلام» and still is not an answer about «أركان الإسلام».
            if head_core:
                head_window = [_core(w) for w in _tokens(sentence)][:HEAD_WINDOW]
                if not _hits_word(head_core, set(head_window)):
                    continue
            # نفس حكم المسار الصارم: كلمات السؤال لازم تكون قريبة من بعض في
            # الجملة. «أقرب نص» كان بيسلّم قاموس «الأدب والنصوص» لسؤال
            # «إيه عاصمة مصر؟» لأن «عاصمة» و«مصر» موجودين في نفس البلوك على
            # بعد ٢٤ كلمة. (١٧ ديسمبر ٢٠٢٦ — قياس حي على a4cd6ae.)
            span = [_core(word) for word in _tokens(sentence)]
            if len(span) > QUOTE_MAX_SPAN_TOKENS:
                continue
            if not _subject_near_head(span, _head_core(asked), asked_set - {_head_core(asked)},
                                      QUOTE_ANCHOR_WINDOW):
                continue
            # كلمة واحدة مشتركة مش كفاية: سؤال «اكتبلي جملة عن تنظيم الوقت»
            # كان بيقتبس صفحة نحو لأن فيها «الوقت». لازم كلمتين، أو كلمة
            # واحدة والجملة تعريف صريح. (١٦ ديسمبر ٢٠٢٦)
            # كلمة واحدة مشتركة تكفي لو هي كلمة موضوع (مصطلح)، ومش كفاية لو
            # كلمة عامة زي «الوقت» أو «الناس». (١٦ ديسمبر ٢٠٢٦: سؤال عن تنظيم
            # الوقت اقتبس صفحة نحو؛ وفي نفس الوقت أسئلة الفقه القصيرة كانت
            # بتترفض لأنها كلمة واحدة.)
            # سؤال تعريف: تعريف صريح، أو عنوان باب/فصل بيسمّي المصطلح.
            if wants_definition and not (_defines(sentence, asked_set)
                                         or _section_title(sentence, asked_set)):
                continue
            # كلمة واحدة مشتركة بقت مش كفاية إلا لو الجملة تعريف أو عنوان
            # موضوع. (١٦ ديسمبر ٢٠٢٦ — الصفحات الغلط طلعت من ٣/٥٠ لـ١٠/٥٠
            # بعد ما «أقرب نص» بقى بيقتبس على كلمة واحدة.)
            if len(shared) == 1:
                only = next(iter(shared))
                if only in GENERIC_WORDS:
                    continue
                if not (_definitional(sentence) or _section_title(sentence, asked_set)):
                    continue
            # النص القريب لازم يغطي نص كلمات السؤال: سؤال «عاصمة أستراليا؟»
            # كان بيقتبس صفحة فيها «عاصمة» بس (عن روما). (١٧ ديسمبر ٢٠٢٦)
            needed = max(1, (len(asked_set) + 1) // 2)
            if (len(shared) < needed
                    and not (_definitional(sentence)
                             or _section_title(sentence, asked_set))):
                continue
            score = (len(shared), len(sentence))
            if best is None or score > best[0]:
                best = (score, sentence, hit)
    if not best:
        return ""
    _, sentence, hit = best
    if len(sentence) > QUOTE_MAX_CHARS:
        sentence = sentence[:QUOTE_MAX_CHARS].rstrip() + " …"
    # التسمية جزء من الأمانة: الطالب لازم يعرف إنه بيقرا نص قريب، مش تعريف
    # حرفي ولا إجابة كاملة. (١٦ ديسمبر ٢٠٢٦ — طلب أحمد: التوسيع بنوع السؤال،
    # والتسمية ظاهرة.)
    defines_term = _defines(sentence, asked_set)
    kind = ("من الكتاب" if (_asks_for_definition(question) and defines_term)
            else "أقرب نص من الكتاب")
    return (f"{kind} · {_book_label(hit)} · ص{hit.get('page')}:\n"
            f"«{sentence}»\n(نص قريب من سؤالك — مش تعريف حرفي ولا إجابة كاملة)")


def best_effort_passage(question: str, hits: list) -> str:
    """أقرب نص من الكتاب بلا شروط تعريف: للمزوّد البطيء.

    مش استشهاد كامل وموسوم كده: الطالب بيشوف صفحة الكتاب اللي اتلقت فعلًا
    بدل ما يفضل مستني. (١٧ ديسمبر ٢٠٢٦ — طلب أحمد: نص مسنود أحسن من سبينر.)
    """
    for hit in hits or []:
        if not _is_book_text(hit):
            continue
        for raw_sentence in _sentence_spans(hit.get("body")):
            sentence = _trim_junk(raw_sentence)
            if not sentence or len(sentence) < 40:
                continue
            # مسار الاحتياط: بنقبل الجملة لو نصها عربي مفهوم، من غير شروط
            # «مش سؤال» — الصفحة دي من الكتاب وفيها المصطلح.
            if _arabic_ratio(sentence) < 0.55:
                continue
            if len(sentence) > QUOTE_MAX_CHARS:
                sentence = sentence[:QUOTE_MAX_CHARS].rstrip() + " …"
            return (f"أقرب حاجة في الكتاب · {_book_label(hit)} · ص{hit.get('page')}:\n"
                    f"«{sentence}»\n(نص من الصفحة — مش إجابة كاملة)")
    return ""


def scanned_notice(hits: list) -> str:
    """سطر يوضّح إن أقرب صفحة للكتاب ممسوحة، فمفيش اقتباس منها."""
    for hit in hits or []:
        if not _is_book_text(hit):
            continue
        key = str(hit.get("doc_id") or "").split(":")[-1]
        if key.startswith(SCANNED_BOOK_PREFIXES):
            return SCANNED_NOTICE
        return ""
    return ""


def _prefer_text(hits: list[dict]) -> list[dict]:
    """لو فيه مقطع فيه نص فعلي، مقطع الفهرس ماياخدش مكانه.

    (١٦ ديسمبر ٢٠٢٦: مقطع «curriculum:chem» اسم بنك بس كان بيطلع قبل
    «curriculum-text:chem_ch1_l6» اللي فيه نص بصفحة ٢٠.)
    """
    text_hits = [hit for hit in hits if not is_index_only(hit)]
    # الكتاب هو المرجع: مقطع كتاب يسبق مقطع سؤال بنك عند التقارب.
    # (١٦ ديسمبر ٢٠٢٦ — طلب أحمد.)
    text_hits.sort(key=lambda hit: 0 if str(hit.get("doc_id") or "").startswith("book-text:") else 1)
    return text_hits or hits


def is_index_only(hit: dict) -> bool:
    """مقطع من فهرس المنهج: اسم بنك + صفحات + كلمات مفتاحية، مش نص الدرس."""
    return str(hit.get("doc_id") or "").startswith("curriculum:")


INDEX_ONLY_RULES = (
    "المصادر اللي فوق دي **فهرس** مش نص درس: فيها اسم البنك والصفحات وكلمات "
    "مفتاحية، مفيش شرح. ممنوع تجاوب السؤال منها. اكتب أول سطر بالحرف: "
    "«مش لاقي نص الدرس ده في المنهج عندي»، وبعده سطر واحد فيه اسم البنك "
    "وأرقام صفحاته **من غير أي أقواس أو علامات**. ممنوع أي رقم أو حكم أو شرح "
    "من دماغك، وممنوع تكتب أي حاجة شكلها تعليمة.")

# أي رد فيه placeholder زي «<اسم البنك>» أو «<الصفحات>» معناه إن الموديل نقل
# التعليمات بدل ما ينفذها. سطر زي ده ممنوع يوصل للطالب. (١٧ ديسمبر ٢٠٢٦ —
# قياس حي: «أنواع البلاغة» رد بـ«بس الموضوع في: <اسم البنك> ص<الصفحات>».)
PLACEHOLDER_RE = re.compile(r"<[^<>\n]{2,40}>")
# الصياغة بتقول إن مفيش نص بيجاوب، مش إن الموضوع مش في المنهج: المقطع ممكن
# يكون موجود والفلتر هو اللي رفضه، والطالب مايقراش إن كتابه مفيهوش الموضوع.
# (١٧ ديسمبر ٢٠٢٦ — «اشرحلي الرابطة التساهمية» والموضوع في بنك الكيمياء.)
PLACEHOLDER_FALLBACK = ("مش لاقي نص يجاوب على السؤال ده عندي، ومش هألّف إجابة "
                        "من غير نص.")


def strip_placeholders(text: str) -> str:
    """يشيل أي سطر فيه placeholder؛ ولو مفيضلش كلام يرجع رفض قصير."""
    body = str(text or "")
    if not has_placeholder(body):
        return body
    kept = [line for line in body.splitlines()
            if line.strip() and not has_placeholder(line)]
    cleaned = "\n".join(kept).strip()
    return cleaned or PLACEHOLDER_FALLBACK


# فحص آخر المطاف: علامة تعليمة **غير متملية** بس، مش أي قوس.
# (١٧ ديسمبر ٢٠٢٦ — طلب أحمد: قالب واحد اتصلح مش كفاية، وفي نفس الوقت
# «س < ٥» إجابة رياضيات سليمة وممنوع تتمسح.)
SLOT_WORDS = ("اسم البنك", "الصفحات", "المادة", "الدرس", "الصفحة",
              "الكتاب", "السؤال", "البنك")
_ANGLE = re.compile(r"<\s*([^<>\n]{0,40}?)\s*>")
_ESCAPED = re.compile(r"&lt;\s*([^&\n]{0,40}?)\s*&gt;")
_ARABIC = re.compile(r"[\u0621-\u064A]")
_DIGIT_OR_MATH = re.compile(r"[0-9\u0660-\u0669=+\-*/\u00d7\u00f7<>]")


def _slot_like(inner: str) -> bool:
    """جوه الأقواس ده تعليمة مااتملتش ولا عملية مقارنة؟"""
    body = str(inner or "").strip()
    if not body:
        return False
    if any(word in body for word in SLOT_WORDS):
        return True
    # نقط / نقاط = خانة فاضية في قالب.
    if not body.strip(".…\u2026"):
        return True
    # عربي جوه قوسين ومن غير أرقام ولا علامة حساب = خانة في قالب.
    if _ARABIC.search(body) and not _DIGIT_OR_MATH.search(body):
        return True
    return False


def has_placeholder(text: str) -> bool:
    """هل الرد فيه علامة تعليمة مااتملتش؟

    بيمسك: `<اسم البنك>` · `<الدرس>` · `<...>` · `&lt;اسم البنك&gt;` · «اسم البنك»
    عريانة. ومابيمسكش: «س < ٥» · «الضغط > ١ جوي» · «x < 5» · «س < ٥ و ص > ٣».
    """
    body = str(text or "")
    if not body:
        return False
    if "اسم البنك" in body:
        return True
    for inner in _ANGLE.findall(body):
        if _slot_like(inner):
            return True
    for inner in _ESCAPED.findall(body):
        if _slot_like(inner):
            return True
    return False


def no_passage_refusal(subject: str, school: bool = True) -> str:
    """رفض صريح لما السؤال في مادة معروفة ومفيش مقطع منها.

    ١٧ ديسمبر ٢٠٢٦ — «مش لاقي ده في كتب نحو عندي» اتقالت لسؤال عن تذكرة قطار،
    والتطبيق بيقول للطالب إنه فهمه غلط. المادة بتتسمّى لسؤال منهجي بس؛
    لسؤال عام الرفض بيتكلم عن المصادر مش عن الكتب.
    """
    name = str(subject or "").strip() or "المادة دي"
    if not school:
        return ("مش لاقي ده في المصادر اللي عندي. جرّب تسأل بصيغة تانية، "
                "أو قول لي مصدر تثق فيه وأنا أقراه.")
    return (f"مش لاقي ده في كتب {name} عندي. جرّب تسأل بصيغة تانية، "
            "أو ابعتلي صفحة الدرس وأنا أقراها.")


def _is_fiqh_source(hit: dict) -> bool:
    name = _norm(str(hit.get("source_name") or ""))
    return any(_norm(word) in name for word in FIQH_SOURCES)


def sharia_off_topic(question: str, hits: list[dict]) -> bool:
    """سؤال شرعي ومفيش مقطع فيه مصطلح موضوعه؟ ساعتها مفيش اقتباس خالص.

    قرار صاحب الحساب (١٧ ديسمبر ٢٠٢٦): «أقرب نص من الكتاب» بيحمي الكيمياء
    والرياضة، مش بيحمي حكم. مقطع طلاق بيرد على سؤال منع الحمل أخطر من مفيش
    رد، لأن الطالب بيقراه كحكم. القاعدة: لازم مصطلح الموضوع نفسه (الخلع،
    الرضاع، الصيام) يكون في المقطع — مش كلمات مشتركة مع السؤال بس.
    """
    from app.brain import sharia_gate

    body = str(question or "")
    religious = is_fiqh_question(body) or bool(
        sharia_gate.classify(body, None)["religious"])
    if not religious:
        return False
    cores = [core for core in _asked_cores(body) if core not in GENERIC_WORDS]
    if not cores:
        return False
    for hit in hits or []:
        text = str(hit.get("body") or "") + " " + str(hit.get("heading") or "")
        pool = {_core(word) for word in _tokens(text)}
        for core in cores:
            if core in pool or any(
                    len(core) >= 4 and len(other) >= 4
                    and (other.startswith(core) or core.startswith(other))
                    for other in pool):
                return False
    return True


STRICT_HAJJ = __import__("re").compile(
    r"(?:^|[^\u0621-\u064A])(?:ال|و|ف|ب|ل)?(?:حج|أحج|احج)(?:$|[^\u0621-\u064A])")


def is_fiqh_question(question: str) -> bool:
    """سؤال فقه؟ الكلمة لازم تكون كلمة، مش جوه كلمة.

    ١٧ ديسمبر ٢٠٢٦ — «حج» جوه «أحجز» خلّت «إزاي أحجز تذكرة قطار من دمياط
    للقاهرة؟» سؤال فقه: الموديل اتقال له «مش لاقي ده في المنهج» فبدأ رده
    بـ«مش لاقي ده فيالمنهج مش من المنهج: ادخل موقع القطار المصري». الفحص
    بقى على حدود الكلمة (app/word_match.py)، زي حارس الفتوى.
    """
    import re as _re

    from app import word_match

    body = _norm(question)
    # «حج» لوحدها استثناء: لواحق الكلمة المسموحة بتخلي «حجة» تساوي «حج»،
    # والفعل «أحج» بيبدأ بألف مش من البادئات. فالكلمة دي ليها شكل صريح.
    if STRICT_HAJJ.search(body):
        return True
    return any(word_match.word_in(_norm(word), body)
               for word in FIQH_MARKERS if word != "حج")


def matching_hits(question: str, hits: list[dict]) -> list[dict]:
    """المقاطع اللي مادتها مادة السؤال. مفيش تطابق = مفيش استشهاد.

    قاعدة ١٦ ديسمبر ٢٠٢٦: فلتر مالاقاش حاجة **يرفض**، مايوسّعش. التوسيع
    (fallback لكل المقاطع) هو اللي خلّى «ما معنى الوضوء؟» يتجاوب باقتباس من
    كتاب البلاغة: صفوف book-text اسم الكتاب فيها في heading وsource_name فاضي،
    فالفلتر رجع فاضي، والكود رجع كل حاجة بدل ما يرفض.
    """
    hits = [hit for hit in hits if relevant_enough(question, hit)]
    if not hits:
        return []
    subject = subject_of(question)
    if not subject and is_fiqh_question(question):
        subject = "فقه"
    if subject in SUBJECT_BOOKS:
        allowed = SUBJECT_BOOKS.get(subject, (subject,))
        kept = _prefer_text([hit for hit in hits
                             if hit_subject(hit) in allowed])
        # مفيش مقطع من مادة السؤال = مفيش استشهاد. التوسيع لمادة تانية هو
        # اللي خلّى سؤال كيمياء يتجاوب بصفحة أحياء. (١٧ ديسمبر ٢٠٢٦)
        if kept:
            return kept
        if subject in SHARIA_FAMILY:
            return []
    if subject:
        named = [hit for hit in hits
                 if hit_subject(hit) == subject or subject in _norm(hit_title(hit))]
        if named:
            return _prefer_text(named)
        # ١٨ ديسمبر ٢٠٢٦ — مادة السؤال معروفة ومفيش مقطع منها: مقطع من مادة
        # تانية **معروفة** مايتقدّمش. «أنواع الصخور» (جغرافيا) استشهدت بكتاب
        # أحياء واقتبست جملة عن تكوين الصخر. المقطع اللي مادته مش معروفة
        # بيعدّي زي ما هو، عشان خريطة المواد لو ناقصة مايتحوّلش السؤال لرفض.
        if subject in SUBJECT_BOOKS:
            hits = [hit for hit in hits
                    if hit_subject(hit) in ("", subject)]
            if not hits:
                return []
    # مادة مش معروفة (أو مش لاقيين كتابها): مقاطع المواد الشرعية مايستشهدش
    # بيها سؤال مش شرعي، والباقي يعدي. لو مفيضلش حاجة، الرد رفض.
    # ومقطع نصه حكم شرعي (طلاق، خلع، رضاع) مايردش على سؤال مش شرعي حتى لو
    # اسم مصدره مش معروف: مقطع طلاق بيرد على سؤال منع الحمل أخطر من مفيش رد،
    # لأن الطالب بيقراه كحكم. (قرار صاحب الحساب، ١٧ ديسمبر ٢٠٢٦.)
    question_is_sharia = bool(is_fiqh_question(question)
                              or subject in SHARIA_FAMILY)
    kept = []
    for hit in hits:
        if hit_subject(hit) in SHARIA_FAMILY:
            continue
        if not question_is_sharia and is_fiqh_question(str(hit.get("body") or "")):
            continue
        kept.append(hit)
    return _prefer_text(kept)


def sources_block(hits: list[dict]) -> str:
    """بلوك المصادر اللي بيدخل للموديل — مرقّم، وفيه الثقة."""
    lines = ["مصادر من الكتاب (استخدمها الأول، وكل استشهاد لازم يكون نصها حرفي):"]
    for index, hit in enumerate(hits, start=1):
        page = hit.get("page")
        name = str(hit.get("source_name") or "الكتاب")
        confidence = hit.get("ocr_confidence")
        note = ""
        if confidence is not None and float(confidence) < 0.7:
            note = f" · ثقة النص ~{round(float(confidence) * 100)}٪ (نص ضعيف)"
        body = str(hit.get("body") or "").strip()
        if SOURCE_MAX_CHARS > 0 and len(body) > SOURCE_MAX_CHARS:
            body = body[:SOURCE_MAX_CHARS].rstrip() + " …"
        lines.append(f"[{index}] {name} · صفحة {page}{note}\n{body}")
    lines.append(
        "لو المقطع فيه «الإجابة» و«الشرح»: ده نص الدرس — ابني الرد على الإجابة "
        "والشرح، وماتعيدش السؤال نفسه كأنه شرح.\n"
        "قواعد الرد: اكتب استشهاد بالشكل [1] بعد كل معلومة من المصادر. "
        "أي جملة مقتبسة لازم تكون منقولة حرفيًا من المصدر. "
        "لو المصادر مش كفاية، قول «مش لاقي ده في المنهج» وما تقدّمش جواب منهجي "
        "من دماغك. أي كلام بره المصادر لازم يكون موسوم «مش من المنهج».")
    if hits and all(is_index_only(hit) for hit in hits):
        lines[-1] = INDEX_ONLY_RULES
    from app.brain import initiative

    lines.append(initiative.RULE)
    return "\n\n".join(lines)


def with_sources(question: str, hits: list[dict]) -> str:
    return f"{question.strip()}\n\n{sources_block(hits)}"


# ١٦ ديسمبر ٢٠٢٦: قبل كده كان مسموح يجاوب من معرفته العامة بوسم. أحمد طلب
# إن السؤال المنهجي إجابته تطلع من مقطع بمصدره أو «مش لاقي ده في المنهج».
NO_SOURCE_INSTRUCTION = (
    "مفيش مقطع مطابق في المنهج للسؤال ده. لو السؤال منهجي (مادة دراسية أو "
    "درس أو سؤال كتاب): قول بالحرف «مش لاقي ده في المنهج» في أول سطر، وبعدها "
    "بس تقدر تقول إن اللي بعده من معرفتك العامة مش من المنهج، وتفضل مسمّيه "
    "«مش من المنهج». ممنوع تقدّم جواب منهجي بلا مقطع مسترجع.")


# سؤال مش منهجي (عاصمة دولة، معلومة عامة): الإجابة من المعرفة العامة،
# من غير رقم صفحة ومن غير سطر «مش لاقي ده في المنهج».
GENERAL_NO_SOURCE_INSTRUCTION = (
    "مفيش مقطع مطابق في كتب المنهج للسؤال ده، والسؤال نفسه مش منهجي. جاوب "
    "من معرفتك العامة مباشرة وبثقة، من غير أي رقم صفحة، ومن غير ما تقول إن "
    "الجواب من المنهج، ومن غير سطر «مش لاقي ده في المنهج». ابدأ بالفعل "
    "الصحيح في أول جملة، وممنوع تفتح بجملة عن «التفكير الشائع» أو «الناس "
    "بتقول» أو تصحيح اعتقاد خاطئ أو أي كلام مش متأكد منه قبل الإجابة.")

def is_school_shaped(question: str) -> bool:
    """السؤال منهجي؟ مادة معروفة، أو علامة شرعية، أو شكل من أشكال المنهج.

    شكل السؤال من مكان واحد بس: curriculum_guard.CURRICULUM_SHAPE. كان هنا
    список تاني بيقرر نفس الحاجة، والاتنين بيختلفوا فالسؤال ياخد مسار
    مختلف حسب مين اشتغل الأول. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
    """
    # كلمة المادة بتحدد العمق، مش الفرع: «إيه أسرع حيوان في العالم؟» و«إزاي
    # أتعلم إنجليزي بسرعة؟» كانوا بيتقالهم «مش لاقي ده في المنهج» لمجرد إن
    # فيهم كلمة مادة. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
    if is_fiqh_question(question):
        return True
    from app.brain import curriculum_guard

    return curriculum_guard.is_curriculum_question(question)


def _hits_cover(question: str, hits: list[dict], strict: bool = False) -> bool:
    """المقاطع المسترجعة بتغطي كلام السؤال فعلاً؟ العتبة نص كلام السؤال،
    وسؤال من كلمة أو كلمتين لازم يتغطى كله: مقطع فيه كلمة واحدة من سؤال
    من كلمتين مش عن السؤال. (١٧ ديسمبر ٢٠٢٦ — «عاصمة أستراليا؟» رجع مقطع
    عن روما لمجرد إن فيه «عاصمة».)
    """
    asked = _asked_cores(question)
    if not asked:
        return True
    asked_set = set(asked)
    have = set()
    for hit in hits or []:
        have |= {_core(w) for w in _tokens(hit.get("body"))}
    shared = len(asked_set & have)
    if len(asked_set) <= 2 or strict:
        # سؤال مش منهجي: لازم المقاطع تغطي كلام السؤال كله، وإلا يبقى
        # «أعلى جبل في العالم؟» يتجاوب باقتباس صفحة عن الصلادة في أحياء.
        return shared == len(asked_set)
    return shared >= len(asked_set) / 2.0


def answer_mode(question: str, hits: list[dict]) -> str:
    """مصدر الإجابة — القرار الوحيد، ومحدش يقرر معاه.

    book              مقاطع بتغطي السؤال: الإجابة من الكتاب.
    curriculum_miss   سؤال منهجي ومفيش مقاطع بتغطيه: «مش لاقي ده في المنهج».
    general           سؤال مش منهجي: معرفة عامة بلا صفحة ولا اقتباس.
    """
    school = is_school_shaped(question)
    if hits and _hits_cover(question, hits, strict=not school):
        return "book"
    if school:
        # سؤال منهجي ومقاطعه ضعيفة: يفضل «book» عشان مسار «أقرب نص من
        # الكتاب» يشتغل، والرفض مكانه لما مفيش أي مقطع خالص.
        return "book" if hits else "curriculum_miss"
    return "general"


def with_no_source(question: str) -> str:
    if not _looks_like_a_question(question):
        return question
    from app.brain import initiative

    instruction = (NO_SOURCE_INSTRUCTION
                   if answer_mode(question, []) == "curriculum_miss"
                   else GENERAL_NO_SOURCE_INSTRUCTION)
    return f"{question.strip()}\n\n{instruction}\n\n{initiative.RULE}"


def warning_line(hits: list[dict]) -> str:
    """مفيش سطر تحذير للطالب، بأي نسبة ثقة.

    «⚠️ النص ده متأكدين منه ~66٪» كان بيوصل للطالب في الرد، وده بيخلي التطبيق
    يبان مش واثق في كتبه، وبيعلّمه مايثقش في كل تالت إجابة. الضمان مكانه
    التغطية والحارس، مش إخلاء مسؤولية في وشه. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
    """
    return ""


NAME_MARKERS = ("لقب", "اسمه", "اسمها", "يسمى", "تسمى", "من هو", "من هي", "مين ",
                "أطلق عليه", "اطلق عليه", "كنيته", "كنيتها")
NUMBER_MARKERS = ("كام", "كم عدد", "عدد ", "سنة كام", "نسبة", "مقدار", "كم ")


def asks_for_name(question: str) -> bool:
    body = _norm(question)
    return any(_norm(marker) in body for marker in NAME_MARKERS)


def asks_for_number(question: str) -> bool:
    body = _norm(question)
    return any(_norm(marker) in body for marker in NUMBER_MARKERS)


def ungrounded_refusal(question: str, hits: list) -> str:
    """مابقاش يرفض قبل الموديل لما فيه مقاطع.

    ١٦ ديسمبر ٢٠٢٦ — قياس الوكيل: كل أسئلة `adab_nusus` كانت بتفتح بسطر
    «الصفحة دي ممسوحة» وبعده رفض، مع إن فيه مقاطع متسترجعة. الرفض مكانه لما
    مفيش أي مقطع (وساعتها `with_no_source` بيقولها للموديل)، والاسم المخترع
    بيتقفل في المخرج بـ`name_guard`.
    """
    return ""


NAME_MARKER_SET = frozenset((
    "هو", "هي", "ابن", "بن", "الشيخ", "الإمام", "الأستاذ", "الدكتور",
    "الكاتب", "المؤلف", "صاحب", "الشاعر", "العالم", "المؤرخ", "الفقيه",
))
# أسماء مش موجودة في المصدر: أي سلسلة كلمتين ورا بعض (٤ حروف أو أكتر) مش
# موجودة في المقاطع = اسم مخترع. كلمة واحدة غريبة ممكن تكون صياغة، مش اسم.
def _unknown_name_run(reply: str, source_tokens: set[str]) -> bool:
    run = 0
    for word in _tokens(reply):
        if word in STOP_WORDS or word in _INSTRUCTION_VERBS or word in NAME_MARKER_SET:
            run = 0
            continue
        if word in source_tokens:
            run = 0
            continue
        if len(word) < 4:
            run = 0
            continue
        # أسماء العلم نادرًا ما تنتهي بتاء مربوطة أو ياء نسبة/جمع مؤنث:
        # «سيرة ذاتية» كانت بتتحسب اسم مخترع. (١٦ ديسمبر ٢٠٢٦)
        if word.endswith(("ه", "ات", "ون", "ين", "يه")):
            run = 0
            continue
        run += 1
        if run >= 2:
            return True
    return False


def name_guard(question: str, reply: str, hits: list) -> str:
    """حارس الاسم في **المخرج**: سؤال اسم وإجابة فيها اسم مش في المصدر ⇒ رفض."""
    if not str(reply or "").strip():
        return ""
    if not (asks_for_name(question) or asks_for_number(question)):
        return ""
    source = " ".join(str(hit.get("body") or "") for hit in (hits or []))
    source_tokens = set(_tokens(source))
    if not source_tokens:
        return ""
    if _unknown_name_run(reply, source_tokens):
        return ("مش لاقي الاسم ده في المنهج." if asks_for_name(question)
                else "مش لاقي الرقم ده في المنهج.")
    return ""
