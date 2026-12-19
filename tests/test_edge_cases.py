"""محقق الحالات الطرفية: تعميم بيتكسر عند صفر أو سالب."""
from app.brain import edge_cases as edge


def test_a_division_by_a_variable_flags_the_zero_case():
    risks = edge.risky_values("1/x")

    assert risks and risks[0]["value"] == 0
    assert "x = 0" in risks[0]["reason"]


def test_a_generalisation_without_an_exception_gets_a_note():
    note = edge.note_for("المعادلة 1/x صحيحة لكل قيمة x")

    assert "التعميم ناقص" in note and "تستثنيها" in note


def test_a_claim_without_a_universal_word_gets_no_note():
    assert edge.note_for("1/x معرّفة لما x ≠ 0") == ""


def test_an_expression_without_a_risk_gets_no_note():
    assert edge.note_for("المعادلة y = 2x + 1 صحيحة لكل قيمة x") == ""


def test_a_square_root_flags_the_negative_case():
    note = edge.note_for("√x معرّفة لكل قيمة x")

    assert "الجذر التربيعي" in note
