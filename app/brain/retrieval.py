"""RAG من جدول واحد في Postgres: tsvector + pg_trgm، من غير أي خدمة تضمين.

البديل القديم (مستودع متجهات خارجي) **مالوش لازمة هنا**، بس مفيش حاجة اتشالت:
المسار ده جديد وجانب القديم، وبيتفتح بـ`KEMET_RAG_TABLE` لو حبينا نستخدمه في الشات.

القاعدة: المطابقة الضعيفة تترفض صريح — مفيش تخمين من باب تاني.
"""

from __future__ import annotations

import os
import re

from sqlalchemy import text

DEFAULT_K = 5
MIN_RANK = 0.005         # أقل ts_rank نقبله (OR بيرجّع ترتيب أضعف من AND)
# ١٧ ديسمبر ٢٠٢٦ — ترشيح بأندر كلمات السؤال قبل الترتيب. **مطفّي افتراضيًا**:
# القياس المحلي (١٥ سؤال، ١٦٨٩ مقطع) غيّر أعلى مقطع في ٢ من ١٥، ومفيش سؤال
# خسر مقاطعه. تغيير المقطع الأول في ١٣٪ مش حاجة تتشحن من غير حكم على الجودة،
# والحكم ده محتاج عين حد يقرأ الإجابتين. بيتفتح بـKEMET_PREFILTER_TERMS=2.
PREFILTER_TERMS = int(os.environ.get("KEMET_PREFILTER_TERMS", "0") or 0)
MIN_TRGM = 0.30          # أقل تشابه ضبابي نقبله في مرحلة الإنقاذ
CHUNK_CHARS = 700
# صفحات الفهرس في آخر الكتاب: أي استشهاد بيها غلط، فبتتشال من نتايج المقاطع الداخلية.
INDEX_PAGE_MIN = int(os.environ.get("KEMET_INDEX_PAGE_MIN", "165") or 165)
# مقطع عنوانه فيه كلمة من السؤال يسبق مقطع الكلمة فيه في المتن بس.
HEADING_BOOST = float(os.environ.get("KEMET_HEADING_BOOST", "1.5") or 1.5)
# tsvector بالـsimple مالوش جذور: «العقيقة» و«بالعقيقة» توكنين مختلفين.
# فبنولّد صيغ السوابق في الاستعلام نفسه، وإلا الكلمة تبقى موجودة والبحث يرجّع صفر.
COVERAGE_BOOST = float(os.environ.get("KEMET_COVERAGE_BOOST", "3.0") or 3.0)
ARABIC_PREFIXES = ("", "و", "ف", "ب", "ك", "ل", "ال", "وال", "فال", "بال", "كال", "لل")


def enabled() -> bool:
    return os.environ.get("KEMET_RAG_TABLE", "").strip().lower() in ("1", "true", "yes")


def chunk_text(body: str, heading: str = "", size: int = CHUNK_CHARS) -> list[dict]:
    """تقطيع بسيط: فقرة/فقرة، ولو الفقرة طويلة بنقسمها بالحجم."""
    chunks: list[dict] = []
    text_body = str(body or "").strip()
    if not text_body:
        return chunks
    for block in re.split(r"\n\s*\n", text_body):
        piece = block.strip()
        while len(piece) > size:
            chunks.append({"heading": heading, "body": piece[:size]})
            piece = piece[size:]
        if piece:
            chunks.append({"heading": heading, "body": piece})
    return chunks


async def ingest(session, doc_id: str, body: str, heading: str = "",
                 page: int = 1) -> int:
    """يحفظ المستند مقسّم، ويرجّع عدد المقاطع."""
    count = 0
    for piece in chunk_text(body, heading):
        await session.execute(
            text(
                "INSERT INTO public.kemet_documents (doc_id, page, heading, body) "
                "VALUES (:doc, :page, :heading, :body)"
            ),
            {"doc": doc_id, "page": page, "heading": piece["heading"],
             "body": piece["body"]},
        )
        count += 1
    await session.commit()
    return count


# كلمات سؤال مش موضوع: وجودها في الاستعلام كان بيغرّق الكلمة النادرة.
# (١٦ ديسمبر ٢٠٢٦: «ما معنى الوضوء؟» رجّع صفحات فيها «معنى» كتير، والوضوء
# موجود في ٣ صفحات بس فماوصلش — شرعي كان ٠/٤ في القياس الحي.)
QUESTION_WORDS = frozenset((
    "معني", "معنى", "المعني", "المعنى", "مقصود", "المقصود", "تعريف", "التعريف",
    "اشرح", "وضح", "فسر", "اذكر", "اذك", "علل", "عدد", "اكتب", "احسب", "بين",
    "كيف", "لماذا", "ماذا", "هل", "ما", "هو", "هي", "الفرق", "المراد", "يعني",
    "عرف", "قارن", "صحح", "اكمل", "أكمل", "اذكرلي", "تكلم", "علي", "عن", "في",
    "من", "الى", "إلى", "على",
    # الصيغ المتصلة بضمير المتكلم: «اشرحلي» مش «اشرح»، وكانت بتفضل كلمة بحث
    # فتغرق المصطلح النادر، والاسترجاع يرجع فهرس بس. (١٧ ديسمبر ٢٠٢٦ —
    # «اشرحلي الرابطة التساهمية» رجّع ٩ صفوف فهرس ومفيش نص.) ومصدر الصيغ
    # دي: ٢٦٠ سؤال من بنك الأسئلة + ٣٠٢ رسالة حقيقية لصاحب الحساب.
    "اشرحلي", "اشرحلى", "وضحلي", "وضحلى", "فسرلي", "فسرلى", "عرفلي", "عرفني",
    "عرّفني", "قوللي", "قولي", "قول", "اذكرلي", "بينلي", "علمني", "فهمني",
    "احكيلي", "وريني", "ورني", "طلعلي", "هاتلي", "ابعتلي", "ابعت", "اعمل",
    "اقترح", "ترجمها", "ارفع", "زود", "خلي", "خليها", "هات",
    "بص", "طب", "انا", "أنا", "اللي", "اول", "أول", "مش", "بس", "دي", "ده",
))


def raw_terms(query: str) -> list[str]:
    """كلمات السؤال بشكلها اللي اتكتب بيه (قبل التطبيع).

    الـtsv مبني على النص الخام، فاللي بيكتب «التساهمية» لازم يلاقي الـlexeme
    «التساهمية»، واللي بيكتب «التساهميه» محتاج الصيغة التانية. (١٧ ديسمبر ٢٠٢٦:
    «التساهمية» لوحدها كانت بترجّع صفر صفوف.)
    """
    body = str(query or "")
    words = [word for word in re.split(r"[^\w\u0621-\u064A]+", body) if word]
    words = [word for word in words if len(word) >= 3]
    return [word for word in words if word not in QUESTION_WORDS]


def query_terms(query: str, drop_question_words: bool = True) -> list[str]:
    """كلمات الاستعلام بعد التطبيع العربي: همزات/تاء مربوطة/تشكيل/أرقام."""
    from app.brain import repeat_detector

    body = repeat_detector.normalise_arabic(str(query or ""))
    words = [word for word in re.split(r"[^\w\u0621-\u064A]+", body) if word]
    words = [word for word in words if len(word) >= 3]
    if drop_question_words:
        kept = [word for word in words if word not in QUESTION_WORDS]
        # لو السؤال كله كلمات سؤال، منرجّعش فاضي — نستخدم اللي عندنا.
        words = kept or words
    return words


def swap_lam_alef(text: str) -> str:
    """«لا» → «ال»: استخراج نص الـPDF بيلخبط اللام-ألف («الإسلامي» →
    «الإسالمي»)، فبنولّد الصيغة التانية ونبحث بالاتنين مع بعض.
    (١٦ ديسمبر ٢٠٢٦ — دفعة نصوص الكتب)"""
    return str(text or "").replace("لا", "ال")


def term_variants(term: str) -> list[str]:
    """الكلمة وكل سوابقها الشائعة (ال/بال/وال/لل…) + صيغة اللام-ألف المقلوبة.

    وكمان الاتجاهين في التاء المربوطة والهمزة، لأن الـtsv محفوظ بالنص الخام:
    «التساهمية» ↔ «التساهميه»، «إزاحة» ↔ «ازاحة». (١٧ ديسمبر ٢٠٢٦)
    """
    bare = term[2:] if term.startswith("ال") and len(term) > 4 else term
    forms = {term}
    # همزة أول الكلمة: ا ↔ أ ↔ إ ↔ آ (قبل تبديل التاء، عشان «ازاحه» توصل لـ«إزاحة»)
    for form in list(forms):
        if form.startswith("ا"):
            for hamza in ("أ", "إ", "آ"):
                forms.add(hamza + form[1:])
        elif form[:1] in ("أ", "إ", "آ"):
            forms.add("ا" + form[1:])
    # رسالة صوتية بتحط ه/ة على كلمة ملهاش تاء مربوطة: «الرضاعه» ← «الرضاع»،
    # و«الحياه» ← «الحياة» (الاتنين). والهمزة الأخيرة: «الشفاء» ↔ «الشفا».
    # (١٧ ديسمبر ٢٠٢٦ — «الرضاعه يعني ايه» رجع رفض شرعي بلا مصدر.)
    for form in list(forms):
        if form.endswith(("ه", "ة")) and len(form) > 4:
            forms.add(form[:-1])
        if form.endswith("ء") and len(form) > 4:
            forms.add(form[:-1])
        elif form.endswith("ا") and len(form) > 4:
            forms.add(form + "ء")
    # وبعدين ة ↔ ه و ى ↔ ي في الآخر على كل الصيغ (الاتجاهين).
    for form in list(forms):
        if form.endswith("ه"):
            forms.add(form[:-1] + "ة")
        if form.endswith("ة"):
            forms.add(form[:-1] + "ه")
        if form.endswith("ي"):
            forms.add(form[:-1] + "ى")
        if form.endswith("ى"):
            forms.add(form[:-1] + "ي")
    variants = set()
    for form in forms:
        bare_form = form[2:] if form.startswith("ال") and len(form) > 4 else form
        variants.add(form)
        for prefix in ARABIC_PREFIXES:
            candidate = prefix + bare_form
            if len(candidate) >= 3:
                variants.add(candidate)
        swapped = swap_lam_alef(form)
        if swapped != form and len(swapped) >= 3:
            variants.add(swapped)
    if bare not in variants and len(bare) >= 3:
        variants.add(bare)
    return sorted(variants)


def ts_query(query: str) -> str:
    """استعلام OR: أي كلمة من السؤال تكفي، والترتيب بـts_rank بعد كده.

    AND (plainto_tsquery) كان بيرجّع صفر على أي سؤال من ٣–٤ كلمات، لأن كلهم
    لازم يبقوا في مقطع واحد — وده اللي وقّع استرجاع كتاب الفقه.
    """
    terms = query_terms(query)
    if not terms:
        return ""
    return " | ".join(terms)


def ts_query_wide(query: str) -> str:
    """نفس OR بس بكل صيغ السوابق — ده اللي `search` بيستخدمه.

    `ts_query` سايب زي ما هو لأن سلوكه متثبّت في اختبار، والتوسيع إضافة جانبه.
    """
    terms = _trim_terms(list(query_terms(query)) + list(raw_terms(query)),
                        limit=MAX_QUERY_TERMS * 2)
    if not terms:
        return ""
    lexemes: list[str] = []
    for term in terms:
        for variant in term_variants(term):
            if variant not in lexemes:
                lexemes.append(variant)
    return " | ".join(lexemes)


_SKELETON_DROP = "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0670\u0640"
_SUPERSCRIPTS = {"\u2070": "0", "\u00b9": "1", "\u00b2": "2", "\u00b3": "3",
                "\u2074": "4", "\u2075": "5", "\u2076": "6", "\u2077": "7",
                "\u2078": "8", "\u2079": "9", "\u207b": "-"}


def _skeleton(text: str) -> str:
    """هيكل النص للمطابقة الحرفية: أرقام موحّدة، وشكل الحروف، ومن غير رموز.

    (١٦ ديسمبر ٢٠٢٦) ¹² و12 و١٢ كانوا بيتعاملوا كإنهم حاجات مختلفة، وده اللي
    خلّى سؤال موجود حرفيًا في البنك ما يتطابقش.
    """
    body = str(text or "")
    for mark in _SKELETON_DROP:
        body = body.replace(mark, "")
    for src, dst in _SUPERSCRIPTS.items():
        body = body.replace(src, dst)
    body = body.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    body = body.replace("\u0623", "\u0627").replace("\u0625", "\u0627").replace("\u0622", "\u0627")
    body = body.replace("\u0649", "\u064a").replace("\u0629", "\u0647")
    return "".join(ch for ch in body if ch.isalnum())


def _heading_ratio(heading: str, terms: list[str]) -> float:
    """نسبة كلمات السؤال اللي موجودة في عنوان المقطع (بعد التطبيع)."""
    from app.brain import repeat_detector

    if not terms or not heading:
        return 0.0
    normalised = repeat_detector.normalise_arabic(str(heading))
    hits = sum(1 for term in terms if term and term in normalised)
    return hits / float(len(terms))


# علامات صفحة فهرس/محتويات في المتن نفسه (مش كل الكتب بتحط الفهرس في الآخر).
INDEX_MARKERS = ("فهرس", "المحتويات", "محتويات")


def _looks_like_index(heading: str, body: str) -> bool:
    from app.brain import repeat_detector

    head = repeat_detector.normalise_arabic(str(heading or "") + " " + str(body or "")[:160])
    return any(marker in head for marker in INDEX_MARKERS)


def _keep(row) -> bool:
    """المقاطع الداخلية: صفحات الفهرس بتترفض خلاص (بالرقم أو بشكل الصفحة)."""
    if not bool(row[5]):
        return True
    if int(row[1] or 0) >= INDEX_PAGE_MIN:
        return False
    return not _looks_like_index(row[2], row[3])


# سقف عدد الكلمات في الاستعلام: نص ملف كامل كاستعلام كان بيخلّي البحث ياخد
# دقائق (١٢٠ حرف = ٢٢.٨ ثانية، ونص الملف = أكتر من ٢٥). (١٧ ديسمبر ٢٠٢٦)
MAX_QUERY_TERMS = int(os.environ.get("KEMET_MAX_QUERY_TERMS", "5"))


def _trim_terms(terms: list[str], limit: int = MAX_QUERY_TERMS) -> list[str]:
    """أول `limit` كلمة، والعربي الأول: كلمات الملف الإنجليزي مش بتفيد كتب عربية."""
    arabic = [t for t in terms if re.search(r"[\u0621-\u064A]", t)]
    other = [t for t in terms if t not in arabic]
    ordered = arabic + other
    seen: list[str] = []
    for term in ordered:
        if term not in seen:
            seen.append(term)
    return seen[:limit]


async def _terms_with_text_rows(session, terms: list[str],
                                include_internal: bool = False) -> list[str]:
    """الكلمات اللي فيه نص حقيقي (مش صفوف فهرس) بيمنطقها، بالترتيب."""
    kept: list[str] = []
    for term in terms:
        expression = " | ".join(term_variants(term))
        if not expression:
            continue
        try:
            row = await session.execute(
                text(
                    "SELECT 1 FROM public.kemet_documents "
                    "WHERE tsv @@ to_tsquery('simple', :q) "
                    "AND doc_id NOT LIKE 'curriculum:%' "
                    "AND (:include_internal OR internal_test = false) LIMIT 1"
                ),
                {"q": expression, "include_internal": include_internal},
            )
            if row.first():
                kept.append(term)
        except Exception:  # noqa: BLE001 — الفحص إضافة، مش شرط
            await session.rollback()
            return terms
    return kept or terms


_DF_CACHE: dict[str, int] = {}
_TOTAL_ROWS: int | None = None
# عدّاد الكلمة المحفوظ يقعد قد إيه قبل ما يتعاد. الكوربس بيتغيّر بالتحميل،
# مش كل ثانية، والقديم بيأثر على «كلمة شائعة ولا لأ» بس.
TERM_DF_TTL_HOURS = 24


async def _stored_term_counts(session, terms) -> dict[str, int]:
    """العدادات المحفوظة للي مش قديم. فاضي لو الجدول مش موجود."""
    if not terms:
        return {}
    try:
        rows = await session.execute(
            text(
                "SELECT term, doc_count FROM public.kemet_term_df "
                "WHERE term = ANY(CAST(:terms AS text[])) "
                "AND computed_at >= now() - make_interval(hours => :ttl)"
            ),
            {"terms": list(terms), "ttl": int(TERM_DF_TTL_HOURS)},
        )
        return {str(row[0]): int(row[1]) for row in rows.fetchall()}
    except Exception:  # noqa: BLE001 — الجدول لسه ماجاش؟ بنحسب زي الأول
        await session.rollback()
        return {}


async def _save_term_counts(session, pairs) -> None:
    """يحفظ العدادات المحسوبة عشان النشر اللي بعده مايعيدهاش."""
    if not pairs:
        return
    try:
        await session.execute(
            text(
                "INSERT INTO public.kemet_term_df (term, doc_count, computed_at) "
                "SELECT t.term, t.n, now() FROM unnest(CAST(:terms AS text[]), "
                "     CAST(:counts AS integer[])) AS t(term, n)"
                " ON CONFLICT (term) DO UPDATE SET doc_count = EXCLUDED.doc_count, "
                "   computed_at = EXCLUDED.computed_at"
            ),
            {"terms": [term for term, _ in pairs],
             "counts": [int(count) for _, count in pairs]},
        )
        await session.commit()
    except Exception:  # noqa: BLE001 — الحفظ تحسين، مش شرط للبحث
        await session.rollback()


async def known_arms(session, arms: list[str]) -> list[str] | None:
    """الأذرع اللي كلمتها موجودة فعلًا في الكوربس. None = مش عارفين، استخدم الكل.

    (١٨ ديسمبر ٢٠٢٦) كل كلمة سؤال بتتوسّع لـ~١٩ صيغة (همزات × سوابق × تاء
    مربوطة)، فالاستعلام بيبقى OR على ٩٦–٥٢٨ ليكسيم. Postgres بيدي كل ليكسيم
    مالوش إحصائية ٠٫٢٪ افتراضي، والـ٢٢٨ ذراع دول بيجمعوا ٤٦٪ من الجدول —
    فبيقدّر إن ٢٠٢٦٠ صف مطابق (الحقيقي ٨٧٧) ويسيب فهرس الـGIN ويمشي
    Seq Scan على ٤٣ ألف صف و١٠٦ ميجا لكل سؤال. القياس: ٤٧٥ مللي بدل ١٥٫٧.

    الذراع اللي ليكسيمه مش في الكوربس بيطابق صفر صف، فشيله مايغيّرش لا
    الصفوف المطابقة ولا ترتيبها — الترتيب نفسه اتقارن ١٠ أسئلة × ٤٠ صف
    لحد ٩ أرقام عشرية وطلع متطابق. اللي بيتغيّر المسار بس.

    الشرط اللي بيحمي الحقيقة: نصفي بس لو فوكابلاري الكوربس مطابق للإصدار
    الحالي للمحتوى. لو الإصدارين مش متساويين (أو مش مسجلين) بنرجّع None
    ونستخدم الأذرع كلها زي الأول، عشان محتوى جديد مايفقدش كلماته.
    """
    if not arms:
        return None
    unique = list(dict.fromkeys(arms))
    try:
        rows = await session.execute(
            text(
                "SELECT term FROM public.kemet_term_df "
                "WHERE term = ANY(CAST(:terms AS text[])) "
                "AND computed_at >= now() - make_interval(hours => :ttl) "
                "AND (SELECT version FROM public.kemet_content_version "
                "     WHERE name = 'lesson_chunks') "
                "  = (SELECT version FROM public.kemet_content_version "
                "     WHERE name = 'term_df')"
            ),
            {"terms": unique, "ttl": int(TERM_DF_TTL_HOURS)},
        )
        present = {str(row[0]) for row in rows.fetchall()}
    except Exception:  # noqa: BLE001 — الجدول لسه ماجاش؟ بنكمّل بالأذرع كلها
        await session.rollback()
        return None
    if not present:
        return None
    return [arm for arm in unique if arm in present]


async def _drop_common_terms(session, terms, include_internal: bool):
    """يشيل الكلمات الشائعة اللي بتطابق نص الفهرس.

    «ايه» بعد التوحيد هي نفس «آية» (آ→ا، ة→ه)، فبتطابق آلاف المقاطع،
    وts_rank_cd بيحسب ترتيب لكل صف مطابق: سؤال «إيه معنى الآية الكريمة» كان
    بياخد ٢٤ ثانية في البحث لوحده. الكلمة اللي بتطابق أكتر من ربع الفهرس
    مش بتميّز حاجة، فبتتشال. (١٧ ديسمبر ٢٠٢٦ — طلب الوالد: التفسير تحت ٨ث.)
    """
    global _TOTAL_ROWS
    if not terms:
        return terms
    try:
        if _TOTAL_ROWS is None:
            _TOTAL_ROWS = int((await session.execute(text(
                "SELECT count(*) FROM public.kemet_documents"))).scalar() or 0)
        # ١٧ ديسمبر ٢٠٢٦ — عدّاد تكرار الكلمة محفوظ في `kemet_term_df`: كان
        # بيتحسب من الأول بعد كل نشر (الذاكرة بتفضى) بـنداء لكل كلمة. القيمة
        # بتتغير بس لما الكوربس يتغير، فبنقرا المحفوظ مرة واحدة، وبنحسب اللي
        # مش موجود أو قديم، وبعدين بنحفظ.
        cached = await _stored_term_counts(session, terms)
        kept = []
        fresh: list[tuple[str, int]] = []
        for term in terms:
            count = _DF_CACHE.get(term)
            if count is None:
                count = cached.get(term)
            if count is None:
                expression = " | ".join(term_variants(term))
                count = int((await session.execute(text(
                    "SELECT count(*) FROM public.kemet_documents "
                    "WHERE tsv @@ to_tsquery('simple', :q) "
                    "AND (:inc OR internal_test = false)"),
                    {"q": expression, "inc": include_internal})).scalar() or 0)
                fresh.append((term, count))
            _DF_CACHE[term] = count
            if _TOTAL_ROWS and count > max(400, int(_TOTAL_ROWS * 0.25)):
                continue
            kept.append(term)
        if fresh:
            await _save_term_counts(session, fresh)
        return kept or terms[-1:]
    except Exception:  # noqa: BLE001 — الحساب ده تحسين، مش شرط للبحث
        return terms


def _exact_probe_sql() -> str:
    """استعلام المطابقة الحرفية، محدود على مقاطع نص المنهج (بنك الأسئلة).

    ١٧ ديسمبر ٢٠٢٦: `body LIKE '%…%'` على كل الجدول كان مسح كامل (١٣١ ميجا،
    ٠٫٢–١٫٨ث في الدور). المطابقة الحرفية اتعملت عشان سؤال الطالب اللي موجود
    حرفيًا في البنك، والبنك هو `curriculum-text:` — فبنحدّد البحث بيه،
    والـbtree بتاع `doc_id` بيخدم البادئة دي، فالمسح الكامل بيروح. (قرار
    الوالد: محدش يعيد فهرس trgm عشان يوفر مساحة.)
    """
    return (
        "SELECT doc_id, page, heading, body, 1.0 AS rank, internal_test, "
        "source_name "
        "FROM public.kemet_documents "
        "WHERE doc_id LIKE 'curriculum-text:%' "
        "AND body LIKE :probe "
        "AND (:include_internal OR internal_test = false) "
        "LIMIT :k"
    )


async def _exact_probe(session, probe: str, k: int,
                       include_internal: bool = False) -> list:
    """صفوف فيها نص السؤال حرفيًا، أو [] لو الاستعلام وقع (إضافة، مش شرط)."""
    try:
        rows = await session.execute(
            text(_exact_probe_sql()),
            {"probe": "%" + probe + "%", "k": k,
             "include_internal": include_internal},
        )
        return rows.fetchall()
    except Exception:  # noqa: BLE001 — إضافة، مش شرط
        await session.rollback()
        return []


async def search(session, query: str, k: int = DEFAULT_K,
                 include_internal: bool = False, timing=None) -> list[dict]:
    """أفضل k مقطع: OR على الكلمات + ts_rank_cd + boost للعنوان، وبعدين trgm لو النتيجة أقل من k.

    `timing` اختياري: دالة بتتنادى باسم كل خطوة عشان نعرف فين ثواني البحث
    بتتصرف. من غيرها السلوك زي ما هو. (١٧ ديسمبر ٢٠٢٦.)
    """
    def _mark(name: str) -> None:
        if timing is not None:
            try:
                timing(name)
            except Exception:  # noqa: BLE001 — القياس مايكسرش البحث
                pass

    body = str(query or "").strip()
    if not body:
        return []
    expression = ts_query_wide(body)
    if not expression:
        return []
    terms = _trim_terms(query_terms(body))
    # كلمة موجودة في صفوف الفهرس بس ومش في أي نص = كلمة تتشال من الاستعلام،
    # مش كلمة تتنطبق عليها. (١٧ ديسمبر ٢٠٢٦: «الرابطة التساهمية الهيدروجينية»
    # رجّعت ١٠ صفوف فهرس و٠ نص لأن كلمة واحدة منها مالقيتش نص.)
    supported = (await _terms_with_text_rows(session, terms, include_internal)
                 if len(terms) <= 6 else terms)
    _mark("terms")
    if supported and len(supported) < len(terms):
        terms = supported
    terms = await _drop_common_terms(session, terms, include_internal)
    _mark("df")
    if terms:
        arms = [variant for term in terms for variant in term_variants(term)]
        # ١٨ ديسمبر ٢٠٢٦ — الأذرع اللي ليكسيمها مش في الكوربس بتطابق صفر صف،
        # وبس هي اللي بتخلي المخطِّط يقدّر ٤٦٪ من الجدول ويسيب الفهرس.
        known = await known_arms(session, arms)
        _mark("arms")
        if known:
            arms = known
        expression = " | ".join(arms)
    # بنجيب أكتر من k عشان الـboost والفلترة يحصلوا قبل القص، مش بعد ما الصفوف تتقطع.
    wide = max(k * 8, 40)
    # ١٧ ديسمبر ٢٠٢٦ — ترشيح قبل الترتيب: `ts_rank_cd` بيحسب لكل صف مطابق،
    # وسؤال بـOR على ٤–٦ كلمات بيطابق عشرات الآلاف. بنجيب مرشحين بأندر
    # كلمات السؤال (مئات الصفوف من الفهرس مباشرة)، وبعدين بنرتّب المرشحين بس
    # بالاستعلام الكامل. الترتيب نفسه مااتغيرش، والمجموعة اللي بتترتب صغرت.
    candidate_expression = expression
    if PREFILTER_TERMS and len(terms) >= 2:
        rarest = sorted(terms, key=lambda t: _DF_CACHE.get(t, 0))[:PREFILTER_TERMS]
        candidate_expression = " | ".join(
            variant for term in rarest for variant in term_variants(term))
    rows = await session.execute(
        text(
            "SELECT doc_id, page, heading, body, "
            "ts_rank_cd(tsv, to_tsquery('simple', :rank_q)) AS rank, internal_test, "
            "source_name "
            "FROM public.kemet_documents "
            "WHERE tsv @@ to_tsquery('simple', :q) "
            "AND (:include_internal OR internal_test = false) "
            # النص قبل الفهرس دايمًا: صفوف الفهرس عبارة عن قوايم كلمات، فبتملى
            # القص بالترتيب وتطرد المقطع الحقيقي بره. (١٧ ديسمبر ٢٠٢٦ — سؤال
            # «اشرحلي الرابطة التساهمية» رجّع ٩ صفوف فهرس و٠ نص.)
            "ORDER BY (CASE WHEN doc_id LIKE 'curriculum:%' THEN 1 ELSE 0 END), "
            # ترتيب ثابت عند تعادل النتيجة: من غيره نفس السؤال بيرجع مقاطع
            # مختلفة كل مرة (٦ نداءات على نفس الكوميت = ٥ إجابات غلط وواحدة صح).
            "rank DESC, doc_id, page LIMIT :k"
        ),
        {"q": candidate_expression, "rank_q": expression, "k": wide,
         "include_internal": include_internal},
    )
    from app.brain import repeat_detector

    # ١٧ ديسمبر ٢٠٢٦: صفوف البحث الرئيسي بتتقرا دلوقتي، قبل استعلام المطابقة
    # الحرفية. لو الاستعلام ده وقع واتعمل rollback، الصفوف اللي في اليد كانت
    # بتضيع معاه والسؤال يرجع «مفيش مقاطع» من غير سبب.
    main_rows = rows.fetchall()
    _mark("fts")
    found = []
    # مطابقة حرفية الأول: أول ٤٠ حرف من سؤال الطالب موجودة في المقطع؟
    # (١٦ ديسمبر ٢٠٢٦) ترتيب ts_rank على OR كان بيرمي السؤال المطابق بره أول
    # ٤٠ مرشح. المقطع اللي فيه السؤال حرفيًا لازم يتقدّم على أي ترتيب.
    probe = " ".join(body.split())[:40].strip()
    if len(probe) >= 12:
        for row in await _exact_probe(session, probe, k, include_internal):
            if not _keep(row):
                continue
            found.append({"doc_id": row[0], "page": row[1], "heading": row[2],
                          "body": row[3], "rank": 2.0, "raw_rank": 1.0,
                          "heading_ratio": 1.0, "coverage": 1.0,
                          "source_name": (row[6] if len(row) > 6 else "") or "",
                          "exact": True})
    _mark("like")
    exact_keys = {item["doc_id"] + str(item["page"]) for item in found}
    for row in main_rows:
        raw = float(row[4])
        if raw < MIN_RANK or not _keep(row):
            continue
        if row[0] + str(row[1]) in exact_keys:
            continue
        ratio = _heading_ratio(row[2], terms) if HEADING_BOOST else 0.0
        # تغطية السؤال: كام كلمة من السؤال موجودة فعلًا في المقطع — OR لوحده
        # بيكافئ مقطع بيکرر كلمة واحدة، والمطلوب مقطع فيه السؤال كله.
        normalised = repeat_detector.normalise_arabic(str(row[3]))
        coverage = (sum(1 for term in terms if term in normalised) / float(len(terms))
                    if terms else 0.0)
        score = raw * (1.0 + HEADING_BOOST * ratio + COVERAGE_BOOST * coverage)
        found.append({"doc_id": row[0], "page": row[1], "heading": row[2],
                      "body": row[3], "rank": score, "raw_rank": raw,
                      "heading_ratio": ratio, "coverage": coverage,
                      "source_name": (row[6] if len(row) > 6 else "") or ""})
    # مطابقة حرفية مطبَّعة: الفروق الشكلية (¹² مقابل 12، الفاصلة العربية،
    # الأقواس، المسافات) كانت بتكسر المطابقة الحرفية، فسؤال في البنك حرفيًا
    # كان بياخد سؤال تاني شبهه. (١٦ ديسمبر ٢٠٢٦ — E131: math_0052 موجود
    # وإجابته ٩/٤، واللي وصل للموديل math_0061 وإجابته ٧/٢.)
    norm_query = _skeleton(body)[:60]
    if len(norm_query) >= 12:
        for item in found:
            if norm_query in _skeleton(str(item.get("body") or "")):
                item["exact"] = True
                item["coverage"] = 1.0
                item["rank"] = float(item.get("rank") or 0.0) + 2.0
    # التغطية الأول: المقطع اللي فيه كل كلمات السؤال يسبق اللي فيه بعضها،
    # وبعدها الترتيب بالنتيجة. من غير كده مقطع بيكرر كلمة واحدة بيغلب مقطع
    # فيه السؤال كله (ده اللي كان بيخلي «محظورات الإحرام» ما تطلعش).
    found.sort(key=lambda item: (1 if item.get("exact") else 0,
                                 round(float(item.get("coverage") or 0.0), 2),
                                 item["rank"]), reverse=True)
    found = found[:k]
    _mark("python")
    if len(found) >= k:
        return found
    try:
        swapped = swap_lam_alef(body)
        if swapped != body:
            found = await _fuzzy(session, swapped, k, found, include_internal)
            if len(found) >= k:
                return found
        return await _fuzzy(session, body, k, found, include_internal)
    except Exception:  # noqa: BLE001 — pg_trgm مش متاح؟ tsvector كفاية
        # من غير rollback الجلسة بتفضل «aborted» وكل استعلام بعدها بيفشل.
        await session.rollback()
        return found[:k]


async def _fuzzy(session, body: str, k: int, found: list[dict],
                 include_internal: bool = False) -> list[dict]:
    """إنقاذ من غير مسح كامل للجدول.

    (١٦ ديسمبر ٢٠٢٦) `body % :q` (pg_trgm) كان بيعدّي على كل صف ويحسب تشابه
    على ٥٤ ألف مقطع → ٤٨ ثانية للبحث. وفهرس trgm نفسه اتشال لأنه كان بياكل
    الفوليوم. البديل: مجموعة مرشحة من فهرس tsv بأطول كلمة في السؤال (حد ٥٠٠
    صف)، وبعدها ILIKE جوّاها بس.
    """
    terms = sorted(query_terms(body), key=len, reverse=True)
    if not terms:
        return found[:k]
    anchor = terms[0]
    try:
        rows = await session.execute(
            text(
                "WITH cand AS ("
                "  SELECT doc_id, page, heading, body, internal_test, source_name"
                "  FROM public.kemet_documents"
                "  WHERE tsv @@ plainto_tsquery('simple', :anchor)"
                "  AND (:include_internal OR internal_test = false)"
                "  LIMIT 500"
                ") SELECT * FROM cand WHERE body ILIKE :like LIMIT :k"
            ),
            {"anchor": anchor, "like": f"%{anchor}%", "k": k,
             "include_internal": include_internal},
        )
    except Exception:  # noqa: BLE001
        await session.rollback()
        return found[:k]
    seen = {item["doc_id"] + str(item["page"]) + item["body"][:40] for item in found}
    for row in rows.fetchall():
        key = row[0] + str(row[1]) + str(row[3])[:40]
        if key in seen or not _keep(row):
            continue
        found.append({"doc_id": row[0], "page": row[1], "heading": row[2],
                      "body": row[3], "rank": MIN_TRGM,
                      "source_name": (row[5] if len(row) > 5 else "") or ""})
        if len(found) >= k:
            break
    return found[:k]


def answer_note(hits: list[dict]) -> str:
    """سطر مصدر لكل مقطع، أو رفض صريح لو مفيش مطابقة كويسة."""
    if not hits:
        return "مش لاقي ده في مستنداتك."
    lines = []
    for hit in hits:
        where = f" — صفحة {hit['page']}" if hit.get("page") else ""
        heading = f" ({hit['heading']})" if hit.get("heading") else ""
        lines.append(f"[{hit['doc_id']}{where}{heading}]")
    return "\n".join(lines)
