"""مصطلح علمي محدد من غير مصدر في الكوربس: يتقال مش عارف، مش يتخمّن.

١٩ ديسمبر ٢٠٢٦ — «اشرحلي الرابطة التساهمية» اتجاوبت بتعريف «الرابطة» ككيان
اجتماعي-اقتصادي (شركة مساهمة). إجابة واثقة وغلط في المنهج أسوأ من «مش عارف».
قرار الوالد: مصطلح علمي محدد ومفيش مصدر → «المصطلح ده محتاج مصدر من كتابك،
مش هخمّن»، مع عرض الشرح لو حب. و«إيه أخبار الكيمياء؟» سؤال عام، بيتجاوب عادي.
"""

import inspect

from app import api
from app.brain import term_guard


def test_the_named_terms_are_recognised():
    for text in ("اشرحلي الرابطة التساهمية", "الرابطة الأيونية", "الانقسام الميوزي",
                 "عايز أفهم الجهاز العصبي", "الميتوكوندريا"):
        assert term_guard.is_specific_term(text) is True, text


def test_a_question_about_the_subject_is_not_a_term():
    for text in ("إيه أخبار الكيمياء؟", "ازاي أذاكر الفيزياء؟", "امتحان الأحياء بكرة",
                 "الرابطة بين مصر والسودان", "ايه معنى كلمة رابطة في القاموس"):
        assert term_guard.is_specific_term(text) is False, text


def test_the_honest_line_does_not_claim_to_know():
    line = term_guard.HONEST_LINE
    assert "مش هخمّن" in line
    assert "مصدر" in line


def test_a_term_with_a_corpus_source_is_left_to_the_normal_path(monkeypatch):
    monkeypatch.setattr(term_guard, "has_corpus_source", lambda text: True)
    assert term_guard.honest_line_for("اشرحلي الرابطة التساهمية") is None


def test_a_term_without_a_corpus_source_gets_the_honest_line(monkeypatch):
    monkeypatch.setattr(term_guard, "has_corpus_source", lambda text: False)
    assert term_guard.honest_line_for("اشرحلي الرابطة التساهمية") == term_guard.HONEST_LINE


def test_the_ask_page_checks_the_term_before_answering():
    source = inspect.getsource(api.chat_stream)
    assert "honest_line_for(" in source
    assert source.index("honest_line_for(") < source.index("search_answers.in_app(")
