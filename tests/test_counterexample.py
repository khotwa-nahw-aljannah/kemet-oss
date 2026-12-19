"""اختبار المثال المضاد: قاعدة وحالات حقيقية، والكسر بيتحسب مش بيتقال."""
import pytest

from app.brain import counterexample as ce


def test_a_universal_rule_is_read_from_the_text():
    assert ce.rule_from("كل إنسان حيوان") == ("إنسان", "حيوان")
    assert ce.rule_from("كل طالب في الفصل ناجح") == ("طالب", "ناجح")
    assert ce.rule_from("مفيش قاعدة هنا") is None


def test_a_case_that_is_a_member_and_not_a_predicate_breaks_the_rule():
    out = ce.check(("إنسان", "حيوان"), [
        {"name": "أحمد", "class": "إنسان", "is_member": True, "is_predicate": True},
        {"name": "الروبوت", "class": "إنسان", "is_member": True, "is_predicate": False},
    ])

    assert out["broken"] is True
    assert [case["name"] for case in out["counterexamples"]] == ["الروبوت"]
    assert "مثال مضاد" in out["text"]


def test_a_case_outside_the_class_does_not_break_the_rule():
    out = ce.check(("إنسان", "حيوان"), [
        {"name": "الشمس", "class": "نجم", "is_member": True, "is_predicate": False}])

    assert out["broken"] is False


def test_a_case_without_a_class_is_refused():
    with pytest.raises(ce.CaseError):
        ce.breaks(("إنسان", "حيوان"), {"name": "أحمد", "is_member": True})


def test_a_rule_with_an_exception_in_the_same_reply_gets_a_note():
    reply = "كل طالب في الفصل ناجح. لكن أحمد طالب ومش ناجح."

    note = ce.note_for(reply)

    assert "استثناء" in note and "لازم تتقيّد" in note


def test_a_plain_rule_without_a_contradiction_gets_no_note():
    assert ce.note_for("كل إنسان حيوان، وده تعريف واضح.") == ""
