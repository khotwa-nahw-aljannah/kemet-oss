"""مراجع المجال المقبول: قيم مستحيلة بتتكشف من الجدول."""
import pytest

from app.brain import solution_domain as domain


def test_a_probability_above_one_is_impossible():
    out = domain.check("احتمال", "1.4")

    assert out["ok"] is False
    assert "مستحيل" in out["text"] and "بين 0 و1" in out["text"]


def test_a_negative_length_is_impossible():
    assert domain.check("طول", -3)["ok"] is False


def test_a_fractional_count_of_people_is_impossible():
    out = domain.check("عدد", "4.5")

    assert out["ok"] is False and "عدد صحيح" in out["text"]


def test_a_valid_value_passes():
    assert domain.check("احتمال", 0.35)["ok"] is True


def test_an_unknown_quantity_is_refused_instead_of_guessed():
    with pytest.raises(domain.DomainError):
        domain.check("لون", 3)


def test_impossible_values_inside_a_reply_produce_notes():
    notes = domain.notes_in("الاحتمال = 1.4 والطول = -3 سم.")

    assert len(notes) == 2
    assert all("مستحيل" in note for note in notes)


def test_a_clean_reply_produces_no_notes():
    assert domain.notes_in("الاحتمال = 0.5 والطول = 3 سم.") == []
