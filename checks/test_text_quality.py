"""جملة الكتاب التالفة مش اقتباس، والمسار الشرعي مايخدمش «أقرب نص».

١٧ ديسمبر ٢٠٢٦: «أقرب نص» وصل الطالب بنص OCR مقلوب، وسؤال طلاق اتجاوب
بصفحة عن الطلاق بالكتابة.
"""
import pytest

from app.brain import rag_chat
from app.brain import text_quality as tq

BROKEN = [
    "البيت من البسيط ولا يعلم قائله(((، إترابا من أترب الرجل أي كثر ماله",
    "المشبهدائاام هو له والمستعار، به المشبه لفظ هو والمستعار",
    "دول 5 حجم الاسطوانة الدائرية القائمة - 177ى جع نضف قطرها (لى) هى",
    "يكون محيط القطاع أقل ما يمكن (©",
    "المشبهدائاام هو له والمستعار، به المشبه لفظ هو والمستعار، به المشبه",
]

CLEAN = [
    "القاعدة: الفاعل اسم مرفوع وعلامة رفعه الضمة الظاهرة على آخره.",
    "تعريفَ الطُّلَّبِ أشهرَ رُوَّادِ النَّهضةِ الأدبيَّةِ الحديثة2.",
    "المشتري هو أكبر كوكب في المجموعة الشمسية ويبلغ قطره 142984 كيلومتر.",
    "هو وظيفة الميتوكوندرياء وهي عضي يوجد في كل من الخلية النباتية والخلية الحيوانية",
]


@pytest.mark.parametrize("sentence", BROKEN)
def test_a_corrupt_sentence_is_not_usable(sentence):
    assert tq.usable(sentence) is False


@pytest.mark.parametrize("sentence", CLEAN)
def test_a_clean_sentence_stays_usable(sentence):
    assert tq.usable(sentence) is True


def test_a_corrupt_sentence_never_becomes_a_quote():
    assert rag_chat._quotable("يكون محيط القطاع أقل ما يمكن (© في المسألة") is False


def test_a_clean_sentence_can_still_be_a_quote():
    assert rag_chat._quotable(CLEAN[0]) is True


def test_the_religious_path_never_serves_the_nearest_passage():
    assert rag_chat.nearest_allowed("إيه حكم الطلاق بالثلاثة مرة واحدة؟") is False
    assert rag_chat.nearest_allowed(
        "ما أركان الصلاة؟",
        [{"doc_id": "book-text:fiqh_maliki_fiqh_maliki_73_110", "heading": ""}]) is False


def test_an_ordinary_question_still_gets_the_nearest_passage():
    assert rag_chat.nearest_allowed("إيه عاصمة مصر؟") is True
    assert rag_chat.nearest_allowed(
        "إيه عاصمة مصر؟",
        [{"doc_id": "book-text:adab_adab_12_3", "heading": "الأدب والنصوص"}]) is True
