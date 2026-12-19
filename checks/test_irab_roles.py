"""توقعات النحو مكتوبة هنا بالإيد، مش مقروءة من الجدول اللي بنختبره.

١٧ ديسمبر ٢٠٢٦: الجدول كان بيقول «اسم كاد منصوب» و«خبر حرف ناسخ مجرور»،
والعيلة كلها كانت خضرا لأن توقعاتها كانت من نفس الجدول.
"""
from app.brain import irab_position as I


def test_the_subject_of_kada_is_marfoo():
    assert I.expected_case("اسم كاد") == I.RAF


def test_the_predicate_of_kada_is_mansoob():
    assert I.expected_case("خبر كاد") == I.NASB


def test_the_predicate_of_inna_is_marfoo():
    assert I.expected_case("خبر حرف ناسخ") == I.RAF


def test_hadhf_al_noon_is_not_a_nominal_mansoob_marker():
    assert "حذف النون" not in I.MARKERS[I.NASB]
    assert "حذف النون" in I.MARKERS[I.JAZM]


def test_mostathna_has_no_single_case():
    assert I.expected_case("مستثنى") is None


def test_the_basics_still_hold():
    assert I.expected_case("فاعل") == I.RAF
    assert I.expected_case("مبتدأ") == I.RAF
    assert I.expected_case("مفعول به") == I.NASB
    assert I.expected_case("اسم إن") == I.NASB
    assert I.expected_case("مضاف إليه") == I.JARR
