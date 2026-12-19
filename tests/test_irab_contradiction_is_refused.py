"""إعراب متناقض مايوصلش للطالب (١٩ ديسمبر ٢٠٢٦).

الردود اللي تحت منقولة بالحرف من الإنتاج: ٥ من ١٠ جمل إعراب رجعوا غلط بثقة.
"""

import inspect

from app.brain import drafting
from app.brain.irab_guard import (
    REFUSAL,
    check,
    final_case,
    looks_like_irab,
    resolve_target,
    target_word,
)

Q = "أعرب كلمة «{word}» في جملة: {sentence}"

CASES = [
    # (الكلمة، الجملة، الرد اللي الإنتاج رجّعه)
    ("الطالب", "الطالبُ المجتهدُ نجحَ",
     "الطالبُ: فاعل مرفوع وعلامة رفعه الضمة، وهو مبتدأ جملة «الطالبُ المجتهدُ» التي في محل رفع مبتدأ."),
    ("جميلًا", "كانَ الجوُّ جميلًا",
     "خَبَرُ كانَ مَرْفُوعٌ وعَلَامَةُ رَفْعِهِ الضَّمَّةُ الظَّاهِرَةُ عَلَى آخِرِهِ."),
    ("العلمَ", "إنَّ العلمَ نورٌ",
     "العلمَ مفعول به ثانٍ لفعل محذوف تقديره «هو»، وعلامة إعرابه السكون الظاهر على الياء، وهو مبتدأ مؤخر."),
    ("الفقيرَ", "أعطيتُ الفقيرَ درهمًا",
     "مش قادر أتأكد من اسم العملة من مصدر موثوق دلوقتي — ومش هخمّن اسم يتحفظ غلط."),
    ("طالبَ", "يا طالبَ العلمِ اجتهدْ",
     "طالبَ: فاعل مرفوع، وعلامة رفعه الضمة الظاهرة، وهو مبتدأ مرفوع، والواو والنون نون نداء."),
]


def test_each_wrong_production_answer_is_refused():
    for word, sentence, answer in CASES:
        assert check(Q.format(word=word, sentence=sentence), answer) == REFUSAL, word


def test_a_correct_parse_is_left_alone():
    assert check(Q.format(word="الطالب", sentence="الطالبُ المجتهدُ نجحَ"),
                 "الطالبُ: مبتدأ مرفوع وعلامة رفعه الضمة الظاهرة على آخره.") == ""
    assert check(Q.format(word="المعلمانِ", sentence="جاءَ المعلمانِ"),
                 "فاعل مرفوع وعلامة رفعه الألف لأنه مثنى.") == ""
    assert check(Q.format(word="رجلٌ", sentence="في البيتِ رجلٌ"),
                 "مبتدأ مؤخر مرفوع، وعلامة رفعه الضمة الظاهرة على آخره.") == ""


def test_an_honest_refusal_is_left_alone():
    assert check(Q.format(word="الكتابَ", sentence="قرأتُ الكتابَ"),
                 "مش لاقي نص الدرس ده في المنهج عندي") == ""


def test_a_non_grammar_question_is_not_touched():
    assert looks_like_irab("ما حكم صلاة الجماعة؟") is False
    assert check("ما حكم صلاة الجماعة؟", "صلاة الجماعة واجبة") == ""


def test_the_word_and_its_case_are_read_from_the_sentence():
    question = Q.format(word="الطالب", sentence="الطالبُ المجتهدُ نجحَ")
    assert target_word(question) == "الطالب"
    assert resolve_target(question) == "الطالبُ"
    assert final_case("الطالبُ") == "رفع"
    assert final_case("الكتابَ") == "نصب"
    assert final_case("جميلًا") == "نصب"
    assert final_case("المعلمانِ") == "رفع"


def test_the_message_path_calls_the_guard():
    source = inspect.getsource(drafting.BrainService._ask)
    assert "irab_guard.check" in source


def test_the_app_chat_path_calls_the_guard():
    from app import api
    source = inspect.getsource(api)
    assert "irab_guard.check" in source
