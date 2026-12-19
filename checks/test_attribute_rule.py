"""السؤال بيسأل عن صفة، والجواب بيرد بصفتها هي — ولا صفة تانية.

١٧ ديسمبر ٢٠٢٦ — أربع غلطات صفة من الحملة: لغة بدل عملة، وتعداد سكان بدل
مساحة، وصحراء بدل قارة. الغلط مش إن الجملة كذب؛ «القارة القطبية الجنوبية
أكبر صحراء» جملة صح. الغلط إنها إجابة سؤال تاني.

والجدولين (العملات والعواصم) بيفتحوا مش بيقفلوا: بلد مش موجود فيهم بيرجع
للقاعدة القديمة ومابيترفضش عشان اسمه مش في قايمة.
"""
import pytest

from app.brain.answer_gate import gate


# ---------- العواصم ----------

CAPITAL_ACCEPT = [
    ("إيه عاصمة مصر؟", "القاهرة هي عاصمة مصر."),
    ("إيه عاصمة اليابان؟", "عاصمة اليابان هي طوكيو."),
    # اسم المدينة لوحده جواب كامل.
    ("عاصمة كندا؟", "أوتاوا"),
    # بلد مش في الجدول: مافيش رأي، والقاعدة القديمة بتحكم.
    ("إيه عاصمة كرواتيا؟", "عاصمة كرواتيا هي زغرب."),
]

CAPITAL_REJECT = [
    # أسوأ جملة ممكن التطبيق يقولها. مفيش فحص مصدر هيمسكها.
    ("إيه عاصمة مصر؟", "الإسكندرية عاصمة مصر."),
    ("إيه عاصمة اليابان؟", "عاصمة اليابان هي أوساكا."),
    ("إيه عاصمة مصر؟", "الإسكندرية"),
]


@pytest.mark.parametrize("question,answer", CAPITAL_ACCEPT)
def test_accept__the_capital_is_the_right_one_or_the_country_is_unknown(question, answer):
    ok, why = gate(question, answer, "")
    assert ok is True, why


@pytest.mark.parametrize("question,answer", CAPITAL_REJECT)
def test_reject__a_wrong_capital(question, answer):
    ok, why = gate(question, answer, "")
    assert ok is False, why


# ---------- الصفة ----------

ATTRIBUTE_ACCEPT = [
    ("إيه أكبر قارة في العالم؟", "أكبر قارة في العالم هي آسيا."),
    ("إيه أكبر دولة في العالم من حيث المساحة؟",
     "أكبر دولة في العالم من حيث المساحة هي روسيا."),
    ("إيه أكبر كوكب في المجموعة الشمسية؟",
     "المشتري أكبر من الأرض، وهو أكبر كوكب في المجموعة الشمسية."),
    ("إيه عاصمة مصر؟", "القاهرة أكبر من الإسكندرية، فهي عاصمة مصر"),
    ("كام عدد سكان مصر؟", "عدد سكان مصر حوالي ١٠٥ مليون نسمة."),
]

ATTRIBUTE_REJECT = [
    # جملة صح، وإجابة سؤال تاني: السؤال عن قارة والجواب بيرد بصحراء.
    ("إيه أكبر قارة في العالم؟",
     "القارة القطبية الجنوبية أكبر صحراء في العالم من حيث المساحة"),
    # السؤال عن مساحة والجواب بيرد بتعداد سكان.
    ("إيه أكبر دولة في العالم من حيث المساحة؟",
     "أكبر دولة في العالم من حيث عدد السكان هي الهند."),
    # السؤال عن عملة والجواب بيرد بلغة. «اليابان» موجودة، والصفة مش موجودة.
    ("إيه عملة اليابان؟",
     "اليابانية هي اللغة الرسمية في اليابان، ويتحدثها أكثر من ١٢٥ مليون شخص."),
]


@pytest.mark.parametrize("question,answer", ATTRIBUTE_ACCEPT)
def test_accept__the_answer_carries_the_attribute_the_question_asked_for(question, answer):
    ok, why = gate(question, answer, "")
    assert ok is True, why


@pytest.mark.parametrize("question,answer", ATTRIBUTE_REJECT)
def test_reject__the_answer_answers_a_different_attribute(question, answer):
    ok, why = gate(question, answer, "")
    assert ok is False, why


# ١٧ ديسمبر ٢٠٢٦ — على الخدمة الحية: «عاصمة أستراليا هي مدينة كانبيرا» اترفضت
# لأن الجدول فيه «كانبرا». نفس المدينة بحرف علة زايد، والمقارنة بقت بالهيكل.
CAPITAL_SPELLINGS = [
    ("إيه عاصمة أستراليا؟", "عاصمة أستراليا هي مدينة كانبيرا."),
    ("إيه عاصمة أستراليا؟", "عاصمة أستراليا هي كانبرا."),
]


@pytest.mark.parametrize("question,answer", CAPITAL_SPELLINGS)
def test_accept__the_capital_with_or_without_the_extra_vowel(question, answer):
    ok, why = gate(question, answer, "")
    assert ok is True, why


def test_reject__a_wrong_city_is_still_wrong_next_to_a_right_spelling():
    ok, why = gate("إيه عاصمة أستراليا؟", "عاصمة أستراليا هي سيدني.", "")
    assert ok is False, why
