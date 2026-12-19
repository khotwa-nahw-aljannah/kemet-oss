"""الاقتباس لازم يكون عن موضوع السؤال، مش بلوك فيه كلماته.

١٧ ديسمبر ٢٠٢٦ — قياس حي: «إيه عاصمة مصر؟» رجع «أقرب نص من الكتاب ·
الأدب والنصوص · ص88» وجملة قاموس فيها «روما عاصمة الدولة الرومانية» ثم
«مصر» بعد عشرات الكلمات. الكلمتين موجودين، والجملة مش عنهم.
"""
from app.brain import rag_chat as R


def _hit(body: str) -> dict:
    return {"doc_id": "book-text:adab_88_1", "body": body, "page": 88,
            "book": "الأدب والنصوص", "score": 1.0}


GLOSSARY = (
    "ونصوصه تاريخ الأدب العربي الكلمة معناها الكلمة معناها روما عاصمة الدولة "
    "الرومانية القديمة بر طاعة صهر قرابة والجمع أصهار تصدعت تفرقت واختلف "
    "قادتها الشدائد المواقف الصعبة ومفردها شديدة الفلك السفن أزن الحرب أقدر "
    "نتائجها مصر القديمة حضارة عريقة على ضفاف النيل"
)


def test_glossary_dump_is_not_a_quote_about_egypt():
    assert R.book_quote_answer("إيه عاصمة مصر؟", [_hit(GLOSSARY)]) == ""


def test_a_real_sentence_still_quotes():
    text = "القاهرة عاصمة مصر وأكبر مدنها، وهي مدينة تاريخية على ضفاف النيل."
    out = R.book_quote_answer("إيه عاصمة مصر؟", [_hit(text)])
    assert "القاهرة" in out, out


def test_nearest_quote_also_requires_the_subject_nearby():
    """«أقرب نص» مش إذن لتجاوز نفس الشرط."""
    assert R.nearest_quote("إيه عاصمة مصر؟", [_hit(GLOSSARY)]) == ""


def test_nearest_quote_still_answers_a_real_sentence():
    text = "القاهرة عاصمة مصر وأكبر مدنها، وهي مدينة تاريخية على ضفاف النيل."
    assert "القاهرة" in R.nearest_quote("إيه عاصمة مصر؟", [_hit(text)])


def test_the_superlative_answer_is_the_claim_clause_only():
    """قايمة قبل الحكم مش جزء من الجواب."""
    from app.tool_executor import _superlative_sentence

    body = ("وترتيبها كالتالي حسب بعدها عن الشمس من الأقرب للأبعد: عطارد الزهرة "
            "الأرض المريخ المشتري زحل أورانوس نبتون المشترى هو أكبر كوكب في "
            "المجموعة الشمسية")
    out = _superlative_sentence(body, "اكبر كوكب المجموعة الشمسية")
    assert out.startswith("المشترى هو أكبر"), out


def test_the_head_word_is_the_subject_not_the_request():
    """«إعراب» هي الطلب، «الطالب» هي الموضوع."""
    from app.brain.rag_chat import _head_core, _asked_cores

    assert _head_core(_asked_cores("إعراب كلمة الطالب في جملة جاء الطالب")) == "طالب"
    assert _head_core(_asked_cores("إيه معنى محلول؟")) == "محلول"


def test_i3rab_verdict_is_narrow_on_purpose():
    """فعل لازم + اسم معرّف = فاعل؛ الفعل المتعدّي يرفض."""
    from app.brain.rag_chat import i3rab_verdict

    out = i3rab_verdict("إعراب كلمة الطالب في جملة جاء الطالب")
    assert out.startswith("«الطالب» بعد فعل «جاء»"), out
    assert i3rab_verdict("إعراب كلمة الكتاب في جملة قرأت الكتاب") == ""


def test_the_grammar_rule_is_found_without_the_literal_word_qaeida():
    """المقطع ممكن يكون نص الصفحة من غير عنوان «القاعدة»."""
    from app.brain.rag_chat import i3rab_rule

    hits = [{"doc_id": "curriculum-text:nahw_0272", "page": 43,
             "body": "الفاعل اسم مرفوع وعلامة رفعه الضمة الظاهرة على آخره، وهو "
                     "الاسم الذي يقع بعد الفعل المبني للمعلوم."},
            {"doc_id": "book-text:phys_1_2", "page": 9,
             "body": "القوة تساوي الكتلة في العجلة."}]
    rule, hit = i3rab_rule(hits)
    assert rule and hit and hit["page"] == 43, (rule, hit)


def test_the_cited_rule_must_name_the_role_and_the_parsed_word():
    from app.brain.rag_chat import i3rab_rule

    hits = [{"doc_id": "curriculum-text:nahw_0272", "page": 43,
             "body": "مفعول به لتعد، ولفظ، ا تقديره: أنتتعد: فعل مضارع مجزوم بلا "
                     "الناهية، والفاعل ضمير مستتر فيه وجوب."}]
    rule, hit = i3rab_rule(hits, "إعراب كلمة الطالب في جملة جاء الطالب", "فاعل")
    assert rule == "" and hit is None


def test_the_rule_is_cited_when_it_names_both():
    from app.brain.rag_chat import i3rab_rule

    hits = [{"doc_id": "curriculum-text:nahw_0272", "page": 43,
             "body": "الطالب فاعل مرفوع وعلامة رفعه الضمة الظاهرة على آخره."}]
    rule, hit = i3rab_rule(hits, "إعراب كلمة الطالب في جملة جاء الطالب", "فاعل")
    assert rule and hit and hit["page"] == 43
