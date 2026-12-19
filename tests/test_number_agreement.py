"""الرقم في أول الرد لازم يطابق الرقم في آخره — الفحص في الاتجاهين.

الحالة الحقيقية (١٩ ديسمبر ٢٠٢٦): سؤال مولات على البرودكشن رجع برد افتتاحيته
«٢ مول» وحسابه «٢٫٧٥ مول».
"""
from __future__ import annotations

from app.brain import number_agreement


CHEM_BAD = """يبلغ عدد مولات ثاني أكسيد الكربون الناتجة ٢ مول.
1. المعادلة الموزونة: CH₄ + 2O₂ → CO₂ + 2H₂O.
2. الكتلة المولية للميثان = 16 جرام/مول.
3. عدد المولات = 44 ÷ 16 = 2.75 مول.
النتيجة النهائية: 2.75 مول من ثاني أكسيد الكربون."""

CHEM_GOOD = """عدد مولات ثاني أكسيد الكربون الناتجة ٢٫٧٥ مول.
1. الكتلة المولية للميثان = 16 جرام/مول.
2. عدد المولات = 44 ÷ 16 = 2.75.
النتيجة: ٢٫٧٥ مول."""

MATH_OK = """قيمة المشتقة عند س = ٢ تساوي صفر.
1) ص' = ٣س² − ٦س.
2) ص' = ١٢ − ١٢ = ٠.
ص' = ٠"""


def test_flags_contradiction_between_opening_and_conclusion():
    found = number_agreement.conflicts(CHEM_BAD)
    assert found, "التناقض بين ٢ و٢٫٧٥ لازم يتلقط"
    assert found[0]["unit"] == "مول"
    assert found[0]["opening"] == "2"
    assert found[0]["closing"] == "2.75"


def test_silent_on_consistent_reply():
    assert number_agreement.conflicts(CHEM_GOOD) == []


def test_silent_on_math_where_question_number_differs_from_result():
    # السؤال فيه ٢ والنتيجة ٠ — ده مش تناقض، دي إجابة.
    assert number_agreement.conflicts(MATH_OK) == []


def test_repair_removes_the_wrong_opening_sentence_only():
    repaired, found = number_agreement.repair(CHEM_BAD)
    assert found, "الإصلاح لازم يبلّغ إنه شال حاجة"
    assert "٢ مول." not in repaired.splitlines()[0]
    assert "2.75 مول" in repaired
    assert "CH₄" in repaired


def test_repair_leaves_consistent_reply_untouched():
    repaired, found = number_agreement.repair(CHEM_GOOD)
    assert repaired == CHEM_GOOD
    assert found == []


def test_arabic_decimal_separator_is_understood():
    reply = "عدد المولات ٢٫٧٥ مول.\nالحساب: 44 ÷ 16 = 2.75.\nالنتيجة: ٢٫٧٥ مول."
    assert number_agreement.conflicts(reply) == []
