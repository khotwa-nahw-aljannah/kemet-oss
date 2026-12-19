"""سلام وسؤال حال مش طلب أخبار ولا سؤال واقعة (١٩ ديسمبر ٢٠٢٦)."""

from app import tool_intent
from app.brain import general_grounding


def test_a_greeting_is_not_a_factual_question():
    # «السلام عليكم» فيها «كم» جوّه «عليكم»، فكانت بتتحوّل لسؤال واقعة.
    assert general_grounding.looks_factual("السلام عليكم") is False


def test_a_real_count_question_is_still_factual():
    assert general_grounding.looks_factual("كم عدد سكان مصر؟") is True
    assert general_grounding.looks_factual("فين تقع البرازيل؟") is True


def test_how_are_you_is_not_a_news_search():
    # «اخبارك ايه» فيها «اخبار» جوّه «اخبارك».
    assert tool_intent.detect("اخبارك ايه") is None
    assert tool_intent.detect("ازيك يا صاحبي") is None


def test_real_news_is_still_a_search():
    hit = tool_intent.detect("اخبار مصر النهاردة ايه؟")
    assert hit and hit[0] == "web.search"


def test_a_word_operation_is_calculated_not_guessed():
    # «١٢ في ٨ كام؟» كانت بتروح للموديل، والموديل ممكن يغلط بثقة.
    from app import tool_intent as ti

    hit = ti.detect("12 في 8 كام؟")
    assert hit and hit[0] == "math.calc" and hit[1]["expression"] == "12*8"
    hit = ti.detect("144 مقسوم على 12 كام؟")
    assert hit and hit[1]["expression"] == "144/12"


def test_a_percentage_is_not_a_plain_subtraction():
    from app import tool_intent as ti

    hit = ti.detect("2500 ناقص 37% كام؟")
    assert hit and hit[1]["expression"] == "2500-2500*37/100"


def test_a_statement_without_a_request_is_not_calculated():
    from app import tool_intent as ti

    assert ti.detect("عندي 3 كتب في 4 رفوف") is None


def test_grammar_questions_find_their_books():
    from app.brain import rag_chat

    assert rag_chat.subject_of("ايه الفرق بين who و whom؟") == "إنجليزي"
    assert rag_chat.subject_of("اشرحلي الفرق بين الضمائر المتصلة والمنفصلة") == "نحو"
    assert rag_chat.subject_of("يعني ايه تفاضل؟") == "رياضيات"
    # مش أي كلمة إنجليزي سؤال قواعد.
    assert rag_chat.subject_of("سعر Lenovo IdeaPad Slim 3 في مصر النهاردة؟") == ""
