"""سؤال ملتبس بين تاريخ وحساب، وعدّ كلمات من غير نص.

القاعدة: لو الرقمين يصلحوا يوم/شهر وفيه سؤال من غير «=» ومن غير فعل حساب،
نسأل «تقصد إيه؟» بدل ما نخمّن. وعدّ الكلمات مش بيعدّ غير نص المستخدم نفسه.
الاختبارات دي مكتوبة قبل الإصلاح، وأهمها اختبارات الاستثناء: أي طلب بياخد
تاريخ (باقي كام يوم، مواعيدي) لازم يفضل شغال وميسألش.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import question_guard, tool_intent


# --- ambiguity is asked about -------------------------------------------------
def test_a_date_shaped_question_asks_which_it_means():
    assert question_guard.clarifying_question("كام 4-26؟") is not None


def test_a_date_shaped_question_with_a_slash_asks_too():
    assert question_guard.clarifying_question("٢/١ كام؟") is not None


def test_an_explicit_equal_sign_is_arithmetic():
    assert question_guard.clarifying_question("15/12 = كام") is None
    assert tool_intent.detect("15/12 = كام")[0] == "math.calc"


def test_an_explicit_calculation_verb_is_arithmetic():
    assert question_guard.clarifying_question("احسب 15/12") is None
    assert tool_intent.detect("احسب 15/12")[0] == "math.calc"


# --- the exclusions: a date that an intent consumes is never ambiguous --------
def test_a_countdown_date_still_computes():
    assert question_guard.clarifying_question("باقي كام يوم على 15/12") is None
    assert tool_intent.detect("باقي كام يوم على 15/12")[0] == "time.until"


def test_my_appointments_on_a_date_are_not_ambiguous():
    assert question_guard.clarifying_question("مواعيدي 15/12") is None


def test_a_plain_date_is_not_a_question():
    assert question_guard.clarifying_question("15/12") is None


def test_numbers_that_cannot_be_a_date_are_arithmetic():
    assert question_guard.clarifying_question("كام 54-9؟") is None
    assert tool_intent.detect("كام 54-9؟")[0] == "math.calc"


# --- counting needs the text ------------------------------------------------
def test_word_count_without_supplied_text_is_chat():
    assert tool_intent.detect("كام كلمة في الجملة دي بتعبر عن الحزن؟") is None


def test_word_count_with_a_colon_still_counts():
    name, payload = tool_intent.detect("عد كلمات: أنا بحب الكيمياء جدا")
    assert name == "text.wordcount"
    assert payload["text"] == "أنا بحب الكيمياء جدا"


def test_word_count_with_a_quoted_text_still_counts():
    name, payload = tool_intent.detect("عد الكلمات «أنا بحب الكيمياء جدا»")
    assert name == "text.wordcount"
    assert "الكيمياء" in payload["text"]
