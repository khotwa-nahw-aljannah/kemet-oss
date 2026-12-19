from kemet_ext import answer_text_audit as A


def test_pronouns_are_extracted_and_an_ambiguous_reference_is_flagged():
    out = A.pronoun_reference("هو الذي قال")
    assert out["pronouns"] == ["هو"] and out["ambiguous"] is True


def test_a_stated_reference_removes_the_ambiguity():
    out = A.pronoun_reference("هو الذي قال", "أحمد")
    assert out["ambiguous"] is False


def test_a_pronoun_check_needs_a_sentence():
    assert A.pronoun_reference("")["ok"] is False


def test_rule_and_example_are_marked_separately():
    out = A.example_validity(True, False, True)
    assert out["separate_marks"] is True and out["rule_correct"] is True
    assert out["example_correct"] is False and out["optional_addition"] is False


def test_an_optional_example_is_not_a_condition_for_the_mark():
    out = A.example_validity(True, False, False)
    assert out["optional_addition"] is True
