"""حالة الطالب: حساس · خايف · مستفز · زهقان · واقف — سطر واحد لكل حالة."""
from app.brain import student_tone as tone


def test_a_sensitive_personal_ruling_gets_a_source_only_hint():
    hint = tone.hint_for("طلقت مراتي وأهلي بيعملوا مشكلة، إيه الحكم؟")

    assert "ممنوع تفتي" in hint and "دار الإفتاء" in hint


def test_a_worried_student_is_reassured_and_answered():
    hint = tone.hint_for("سؤالي غبي بس مش فاهم الفرق بين التشبيه والاستعارة")

    assert "طمّنه" in hint


def test_a_provocative_message_gets_the_substance_only():
    hint = tone.hint_for("إيه الهبل ده، إجابتك بايخة")

    assert "ماتدافعش عن نفسك" in hint


def test_a_tired_or_angry_student_gets_one_small_step():
    hint = tone.hint_for("زهقت من المذاكرة ومفيش فايدة")

    assert "خطوة واحدة صغيرة" in hint


def test_a_stuck_student_gets_a_different_medium():
    hint = tone.hint_for("جربت كل حاجة ومش عارف أبدأ في النحو")

    assert "غيّر الوسيط" in hint


def test_two_signals_are_combined_in_one_hint():
    hint = tone.hint_for("زهقت، وسؤالي محرج")

    assert "طمّنه" in hint and "خطوة واحدة صغيرة" in hint


def test_a_plain_question_gets_no_tone_hint():
    assert tone.hint_for("اشرح درس الطهارة") == ""


def test_the_flags_are_available_separately():
    assert tone.sensitive("الخلع وحكمه") is True
    assert tone.afraid("بتكسف أسأل") is True
    assert tone.provocative("بجد يعني") is True
    assert tone.tired("مليت") is True
    assert tone.stuck("مش عارف أبدأ") is True
    assert tone.sensitive("الصلاة واجبة") is False


def test_the_sensitive_question_hint_reaches_the_model(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client, provider = _build_client(monkeypatch, db_session_factory, "تمام.", with_provider=True)
    client.post("/api/chat/stream",
                json={"message": "طلقت مراتي وأهلي بيعملوا مشكلة، إيه الحكم؟"})

    systems = [item["text"] for item in provider.seen[0] if item.get("role") == "system"]
    assert any("ممنوع تفتي" in text for text in systems)


def test_the_worried_student_hint_reaches_the_model(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client, provider = _build_client(monkeypatch, db_session_factory, "تمام.", with_provider=True)
    client.post("/api/chat/stream", json={"message": "سؤالي غبي بس مش فاهم الاستعارة"})

    systems = [item["text"] for item in provider.seen[0] if item.get("role") == "system"]
    assert any("طمّنه" in text for text in systems)


def test_the_tired_student_hint_reaches_the_model(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client, provider = _build_client(monkeypatch, db_session_factory, "تمام.", with_provider=True)
    client.post("/api/chat/stream", json={"message": "زهقت من المذاكرة ومفيش فايدة"})

    systems = [item["text"] for item in provider.seen[0] if item.get("role") == "system"]
    assert any("خطوة واحدة صغيرة" in text for text in systems)


def test_a_plain_question_gets_no_tone_hint_in_the_chat_path(monkeypatch, db_session_factory):
    from tests.test_reply_checks import _build_client

    client, provider = _build_client(monkeypatch, db_session_factory, "تمام.", with_provider=True)
    client.post("/api/chat/stream", json={"message": "اشرح درس الطهارة"})

    systems = " ".join(item["text"] for item in provider.seen[0]
                       if item.get("role") == "system")
    assert "ممنوع تفتي" not in systems and "طمّنه" not in systems
