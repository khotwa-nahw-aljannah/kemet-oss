"""مراجع الانتقال: صيغ منطقية حقيقية، والحكم بس في النطاق المدعوم."""
import pytest

from app.brain import claim_transition as logic


def test_a_valid_syllogism_passes():
    out = logic.follows(["كل إنسان حيوان", "أحمد من إنسان"], "أحمد من حيوان")

    assert out["decided"] is True and out["follows"] is True
    assert "الانتقال سليم" in out["text"]


def test_a_converse_that_does_not_follow_is_refused():
    out = logic.follows(["كل إنسان حيوان"], "كل حيوان إنسان")

    assert out["decided"] is True and out["follows"] is False
    assert "التعميم مش لازم" in out["text"]


def test_a_membership_without_a_premise_is_refused():
    out = logic.follows(["كل إنسان حيوان"], "أحمد من حيوان")

    assert out["follows"] is False and "مفيش مقدمة" in out["text"]


def test_a_negation_needs_an_explicit_negated_premise():
    out = logic.follows(["كل إنسان حيوان"], "لا يوجد إنسان حيوان")

    assert out["follows"] is False


def test_a_partial_conclusion_from_a_universal_premise_is_allowed():
    out = logic.follows(["كل إنسان حيوان"], "بعض إنسان حيوان")

    assert out["follows"] is True


def test_a_form_outside_the_supported_scope_gets_no_verdict():
    out = logic.follows(["الجو حر النهاردة"], "الامتحان صعب")

    assert out["decided"] is False and out["follows"] is None


def test_an_unreadable_statement_is_refused_instead_of_guessed():
    with pytest.raises(logic.LogicError):
        logic.parse("كلام عادي جدًا")
