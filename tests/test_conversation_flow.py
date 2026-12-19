"""تدفق المحادثة: مقاطعة · تصحيح متأخر · اختصار مفرط."""
from app.brain import conversation_flow as flow


def test_cancelling_the_previous_answer_gets_a_clean_start_hint():
    hint = flow.hint_for("استنى، سيبك من ده، سؤالي التاني")

    assert "بيوقف اللي فات" in hint


def test_a_late_correction_of_the_input_gets_a_recalculate_hint():
    hint = flow.hint_for("في الحقيقة الرقم كان 7 مش 3")

    assert "بيصحح معطى" in hint and "أعد الحساب" in hint


def test_asking_for_the_answer_only_then_not_understanding_gets_a_steps_hint():
    hint = flow.hint_for("مش فاهم", history=["عايز الناتج بس"])

    assert "الخطوات" in hint


def test_being_confused_without_an_earlier_brief_request_gets_no_hint():
    assert flow.hint_for("مش فاهم", history=["اشرح الدرس"]) == ""


def test_a_plain_question_gets_no_hint():
    assert flow.hint_for("اشرح درس الطهارة") == ""


def test_the_flags_are_available_separately():
    assert flow.cancelled("بلاش") is True
    assert flow.corrects_input("تصحيح: المعطى غلط") is True
    assert flow.over_brief("مش فاهم", ["الحل بس"]) is True
    assert flow.over_brief("مش فاهم", ["الحل بس"]) is True


def test_the_late_correction_hint_reaches_the_model(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client, provider = _build_client(monkeypatch, db_session_factory, "تمام.", with_provider=True)
    client.post("/api/chat/stream", json={"message": "في الحقيقة الرقم كان 7 مش 3"})

    systems = [item["text"] for item in provider.seen[0] if item.get("role") == "system"]
    assert any("بيصحح معطى" in text for text in systems)


def test_the_impossible_request_hint_reaches_the_model(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client, provider = _build_client(monkeypatch, db_session_factory, "تمام.", with_provider=True)
    client.post("/api/chat/stream", json={"message": "ابعت واتساب لأحمد وقوله إني جاي"})

    systems = [item["text"] for item in provider.seen[0] if item.get("role") == "system"]
    assert any("بره إمكاناتي" in text for text in systems)
