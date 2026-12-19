"""إشارات الطالب: لغة السؤال والاستعجال — سطور نظام بس عند الحاجة."""
from app.brain import student_signals as signals


def test_an_english_question_gets_an_arabic_answer_hint():
    hint = signals.language_hint("Explain the difference between mitosis and meiosis")

    assert "بالعربي" in hint and "بين قوسين" in hint


def test_a_mixed_message_gets_one_language_hint():
    hint = signals.language_hint("اشرح الـ osmosis بسرعة")

    assert "خلط" in hint and "عربي" in hint


def test_an_arabic_question_gets_no_language_hint():
    assert signals.language_hint("اشرح الفرق بين التشبيه والاستعارة") == ""


def test_the_language_is_detected_from_the_text():
    assert signals.language_of("hello world") == "إنجليزي"
    assert signals.language_of("اشرح osmosis") == "مختلط"
    assert signals.language_of("اشرح الاستعارة") == "عربي"
    assert signals.language_of("   ") == "فاضي"


def test_deadline_pressure_gets_a_quality_keeping_hint():
    hint = signals.pressure_hint("الامتحان بكرة ومعايا ساعة بس")

    assert "ماتقلّلش الجودة" in hint
    assert "أول خطوة" in hint


def test_a_normal_question_gets_no_pressure_hint():
    assert signals.pressure_hint("اشرح درس الطهارة") == ""


def test_the_hints_are_collected_together():
    assert len(signals.hints("Explain osmosis, الامتحان بكرة")) == 2
    assert signals.hints("اشرح درس الطهارة") == []


def test_the_english_hint_reaches_the_model_in_the_chat_path(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client, provider = _build_client(monkeypatch, db_session_factory, "الانقسام نوعان.",
                                     with_provider=True)
    client.post("/api/chat/stream",
                json={"message": "Explain the difference between mitosis and meiosis"})

    systems = [item["text"] for item in provider.seen[0] if item.get("role") == "system"]
    assert any("بالعربي" in text for text in systems)


def test_the_pressure_hint_reaches_the_model_in_the_chat_path(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client, provider = _build_client(monkeypatch, db_session_factory, "تمام.", with_provider=True)
    client.post("/api/chat/stream", json={"message": "الامتحان بكرة ومعايا ساعة بس"})

    systems = [item["text"] for item in provider.seen[0] if item.get("role") == "system"]
    assert any("ماتقلّلش الجودة" in text for text in systems)


def test_a_plain_arabic_question_gets_neither_hint(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client, provider = _build_client(monkeypatch, db_session_factory, "تمام.", with_provider=True)
    client.post("/api/chat/stream", json={"message": "اشرح درس الطهارة"})

    systems = " ".join(item["text"] for item in provider.seen[0]
                       if item.get("role") == "system")
    assert "بالعربي المصري البسيط" not in systems
    assert "ماتقلّلش الجودة" not in systems
