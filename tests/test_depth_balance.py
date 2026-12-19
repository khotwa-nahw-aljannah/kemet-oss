"""ميزان عمق التفكير: مادة حقيقية ← عمق وميزانية وسطر نظام."""
from app.brain import depth_balance as depth


def test_the_subject_is_read_from_the_question():
    assert depth.subject_of("أعرب: الطالبُ مجتهدٌ") == "نحو"
    assert depth.subject_of("احسب مساحة الدائرة") == "رياضيات"
    assert depth.subject_of("إيه حكم صلاة الجماعة؟") == "فقه"
    assert depth.subject_of("ازيك يا كيميت") == "عام"


def test_each_subject_has_its_own_depth_and_what_to_verify():
    math = depth.depth_for("رياضيات")
    fiqh = depth.depth_for("فقه")

    assert math[0] > fiqh[0]
    assert "التعويض" in math[2]
    assert "المصدر" in fiqh[2]


def test_the_hint_reaches_the_model_for_a_real_subject():
    hint = depth.hint_for("احسب مساحة الدائرة")

    assert "المادة: رياضيات" in hint and "التعويض" in hint


def test_a_general_question_gets_no_depth_hint():
    assert depth.hint_for("ازيك يا كيميت") == ""


def test_the_budget_follows_the_subject_and_the_deep_tier_adds_more():
    math = depth.budget_for("احسب مساحة الدائرة")
    general = depth.budget_for("ازيك يا كيميت")
    deep = depth.budget_for("احسب مساحة الدائرة", "deep")

    assert math.max_checks > general.max_checks
    assert deep.max_checks == math.max_checks + 2
    assert deep.max_passes == math.max_passes + 1
