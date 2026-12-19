"""تصحيح معادلة مش متوازنة مش زي ادعاء إنها متوازنة.

رد المعلم بيقول: «H2 + O2 -> H2O مش متوازنة، لازم 2H2 + O2 -> 2H2O». الحارس
كان بيعدّ المعادلة الأولى غلطة في الرد ويصحّحها للطالب، وده تصحيح لحاجة صح.
اللي لازم يتلقط هو رد بيعرض المعادلة الغلط كأنها الجواب.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.brain import reply_checks


def test_a_teacher_reply_that_calls_it_unbalanced_is_not_flagged():
    reply = "H2 + O2 -> H2O مش متوازنة، لازم 2H2 + O2 -> 2H2O"
    assert reply_checks.chem_notes(reply) == []


def test_an_answer_that_presents_the_unbalanced_equation_is_flagged():
    assert reply_checks.chem_notes("المعادلة هي H2 + O2 -> H2O وده الناتج")


def test_a_balanced_answer_is_not_flagged():
    assert reply_checks.chem_notes("2H2 + O2 -> 2H2O") == []


def test_saying_only_unbalanced_is_not_a_contradiction():
    """«مش متوازنة» جواها «متوازنة»: النفي مش إثبات."""
    from app.brain import answer_consistency
    assert answer_consistency.contradictions("H2 + O2 -> H2O مش متوازنة") == []


def test_saying_both_really_is_a_contradiction():
    from app.brain import answer_consistency
    assert answer_consistency.contradictions("المعادلة متوازنة. وبعدين: المعادلة مش متوازنة")
