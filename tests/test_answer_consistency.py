"""التناقض داخل الرد: قيمتين لنفس الكمية أو حكمين متضادين."""
from app.brain import answer_consistency as consistency


def test_two_values_for_the_same_quantity_are_flagged():
    notes = consistency.notes_in("الاحتمال = 0.5، وبعد الحساب الاحتمال = 0.8.")

    assert len(notes) == 1
    assert "قيمتين مختلفتين" in notes[0]


def test_one_value_mentioned_twice_is_fine():
    assert consistency.notes_in("الاحتمال = 0.5 والتفسير إن الاحتمال 0.5.") == []


def test_two_different_quantities_are_not_a_conflict():
    assert consistency.notes_in("الطول = 3 والزمن = 5.") == []


def test_contradictory_verdicts_are_flagged():
    notes = consistency.notes_in("المعادلة متوازنة، لكن في الحقيقة مش متوازنة.")

    assert notes and "حكم واحد" in notes[0]


def test_a_clean_reply_gets_no_notes():
    assert consistency.notes_in("المساحة = 78.5 سم² والاحتمال = 0.25.") == []


def test_arabic_digits_are_compared_as_numbers():
    notes = consistency.notes_in("الطول = ٣ سم، وبعد التصحيح الطول = 4 سم.")

    assert notes and "طول" in notes[0]


def test_end_to_end_a_self_contradicting_reply_shows_a_note(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client = _build_client(monkeypatch, db_session_factory,
                           "الاحتمال = 0.5، وبعد الحساب الاحتمال = 0.8.")
    response = client.post("/api/chat/stream", json={"message": "الاحتمال 0.5 و0.8 إيه؟"})

    assert response.status_code == 200
    assert "قيمتين مختلفتين" in response.text
