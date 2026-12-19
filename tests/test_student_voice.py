"""نبرة الطالب."""
from __future__ import annotations

from app.brain import student_voice as sv


def test_egyptian_markers_are_detected():
    assert sv.dialect_of("مش فاهم ازاي احل المسألة دلوقتي") == "مصري"


def test_msa_markers_are_detected():
    assert sv.dialect_of("لماذا لا يمكن ذلك، وهذا حيث أن") == "فصحى"


def test_a_mix_is_named_as_a_mix():
    assert sv.dialect_of("مش فاهم لماذا هذا كذلك") == "مختلط"


def test_no_markers_means_unknown():
    assert sv.dialect_of("الوصال مكروه") == "غير محدد"


def test_the_voice_line_follows_the_student():
    assert "بالمصري" in sv.voice_line("مش عايز افهم ازاي")
    assert "بعربي واضح" in sv.voice_line("لماذا هذا كذلك")
    assert sv.voice_line("الوصال مكروه") == ""


def test_a_formal_reply_to_an_egyptian_question_is_a_mismatch():
    assert sv.formality_mismatch("مش فاهم ازاي", "ليس هذا كذلك حيث أن") is True
    assert sv.formality_mismatch("مش فاهم ازاي", "مش مشكلة، خلاص كده") is False
