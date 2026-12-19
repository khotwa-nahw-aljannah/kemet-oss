"""«مسنود» لازم يكون معاها مصدر بالاسم.

١٧ ديسمبر ٢٠٢٦: خمس إجابات عن عاصمة مصر طلعت grounded_verified ومعاها
sources: [] — تسمية بتدّعي أكتر من الحقيقة.
"""
from app.brain import general_grounding as G


def test_a_claim_with_a_named_source_is_grounded():
    assert G.status_for("القاهرة", ["Cairo"]) == "grounded_verified"


def test_a_claim_with_no_named_source_is_not_called_grounded():
    assert G.status_for("القاهرة", []) == "answered_unsourced"


def test_no_claim_is_not_confirmed():
    assert G.status_for("", ["Cairo"]) == "not_confirmed"
