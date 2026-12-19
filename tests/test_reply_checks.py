"""فحوصات الرد: بتشتغل على رد حقيقي وبتفضل ساكتة لما الرد سليم."""
from app.brain import reply_checks


def test_an_unbalanced_equation_in_the_reply_produces_one_note():
    notes = reply_checks.notes("وازن: H2 + O2 -> H2O", "المعادلة: H2 + O2 -> H2O")

    assert [note["kind"] for note in notes] == ["chem"]
    assert "مش متوازنة" in notes[0]["text"]


def test_a_balanced_equation_produces_no_note():
    assert reply_checks.notes("وازن", "CH4 + 2O2 -> CO2 + 2H2O") == []


def test_a_contradictory_irab_claim_is_flagged():
    notes = reply_checks.notes("أعرب: الطالب", "الطالبَ مبتدأ منصوب بالفتحة.")

    assert [note["kind"] for note in notes] == ["irab"]
    assert "مبتدأ" in notes[0]["text"] and "رفع" in notes[0]["text"]


def test_a_correct_irab_claim_is_silent():
    assert reply_checks.notes("أعرب: الطالب", "الطالبُ مبتدأ مرفوع بالضمة.") == []


def test_a_trend_claim_against_the_question_points_is_flagged():
    question = "من الرسم: (0,0) (2,10) (4,20) — إيه العلاقة؟"
    notes = reply_checks.notes(question, "العلاقة عكسية بين المتغيرين.")

    assert [note["kind"] for note in notes] == ["graph"]
    assert "طردي" in notes[0]["text"]


def test_a_matching_trend_claim_is_silent():
    question = "من الرسم: (0,0) (2,10) (4,20) — إيه العلاقة؟"

    assert reply_checks.notes(question, "العلاقة طردية.") == []


def test_plain_prose_gets_no_notes_at_all():
    assert reply_checks.notes("صباح الخير", "صباح النور يا أحمد.") == []


def _build_client(monkeypatch, db_session_factory, reply, with_provider=False):
    import asyncio
    import uuid
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app import api, model_registry, tool_intent
    from app.db import get_session
    from app.security import get_current_user

    class _Echo:
        def __init__(self):
            self.seen = []

        async def stream(self, messages):
            self.seen.append(messages)
            yield reply

    monkeypatch.setattr(tool_intent, "handle", lambda text: asyncio.sleep(0, result=None))
    monkeypatch.setattr(tool_intent, "detect", lambda text: None)
    monkeypatch.setattr(model_registry, "usable", lambda: [SimpleNamespace(key="fake")])
    provider = _Echo()
    monkeypatch.setattr(model_registry, "build", lambda entry: provider)
    monkeypatch.setattr(model_registry, "record", lambda *a, **k: None)

    app = FastAPI()
    app.include_router(api.router)
    owner = uuid.uuid4()

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    client = TestClient(app, raise_server_exceptions=False)
    return (client, provider) if with_provider else client


def test_end_to_end_the_chat_path_flags_a_wrong_equation(monkeypatch, db_session_factory):
    client = _build_client(monkeypatch, db_session_factory,
                           "المعادلة: H2 + O2 -> H2O")
    response = client.post("/api/chat/stream", json={"message": "وازن: H2 + O2 -> H2O"})

    assert response.status_code == 200
    assert "مش متوازنة" in response.text


def test_end_to_end_a_balanced_equation_gets_no_checker_note(monkeypatch, db_session_factory):
    client = _build_client(monkeypatch, db_session_factory,
                           "المعادلة: CH4 + 2O2 -> CO2 + 2H2O")
    response = client.post("/api/chat/stream", json={"message": "اكتب احتراق الميثان"})

    assert response.status_code == 200
    assert "مش متوازنة" not in response.text


def test_end_to_end_a_contradictory_irab_claim_is_flagged_in_the_chat_path(monkeypatch,
                                                                          db_session_factory):
    client = _build_client(monkeypatch, db_session_factory,
                           "الطالبَ مبتدأ منصوب بالفتحة.")
    response = client.post("/api/chat/stream", json={"message": "أعرب: الطالبُ مجتهدٌ"})

    assert response.status_code == 200
    assert "مبتدأ" in response.text and "رفع" in response.text


def test_end_to_end_a_trend_claim_against_the_points_is_flagged(monkeypatch, db_session_factory):
    client = _build_client(monkeypatch, db_session_factory, "العلاقة عكسية.")
    response = client.post("/api/chat/stream",
                           json={"message": "من الرسم: (0,0) (2,10) (4,20) — إيه العلاقة؟"})

    assert response.status_code == 200
    assert "طردي" in response.text


def test_a_transition_that_does_not_follow_is_flagged():
    notes = reply_checks.notes(
        "ليه؟", "بما أن كل إنسان حيوان، إذن كل حيوان إنسان.")

    assert [note["kind"] for note in notes] == ["transition"]
    assert "مش لازم" in notes[0]["text"]


def test_explaining_a_common_mistake_does_not_trigger_the_irab_note():
    reply = ("الصح إن الطالبُ مبتدأ مرفوع، لكن فيه غلط شائع إن حد يقول "
             "الطالبَ مبتدأ منصوب.")

    assert reply_checks.irab_notes(reply) == []


def test_the_clarity_hint_reaches_the_model_in_the_chat_path(monkeypatch,
                                                             db_session_factory):
    client, provider = _build_client(monkeypatch, db_session_factory, "تمام.",
                                     with_provider=True)
    client.post("/api/chat/stream",
                json={"message": "اشرح الفرق بين التشبيه والاستعارة وأثبت أيهم أبلغ"})

    systems = [item["text"] for item in provider.seen[0] if item.get("role") == "system"]
    assert any("أكتر من مطلوب" in text for text in systems)


def test_a_clear_question_gets_no_clarity_hint(monkeypatch, db_session_factory):
    client, provider = _build_client(monkeypatch, db_session_factory, "٩٦.", with_provider=True)
    client.post("/api/chat/stream", json={"message": "احسب 12*8"})

    systems = [item["text"] for item in provider.seen[0] if item.get("role") == "system"]
    assert not any("أكتر من مطلوب" in text for text in systems)


def test_end_to_end_a_broken_transition_shows_a_note(monkeypatch, db_session_factory):
    client = _build_client(monkeypatch, db_session_factory,
                           "بما أن كل إنسان حيوان، إذن كل حيوان إنسان.")
    response = client.post("/api/chat/stream", json={"message": "طب ده صح؟"})

    assert response.status_code == 200
    assert "الانتقال مش لازم" in response.text


def test_a_reasoning_loop_in_the_reply_is_flagged():
    reply = ("الاستعارة تشبيه حُذف أحد طرفيه. الاستعارة تشبيه حُذف أحد طرفيه. "
             "الاستعارة تشبيه حُذف أحد طرفيه.")

    notes = reply_checks.notes("اشرح الاستعارة", reply)

    assert any(note["kind"] == "loop" for note in notes)
    assert "بيكرر" in notes[0]["text"]


def test_a_rule_with_an_exception_in_the_reply_is_flagged():
    reply = "كل طالب في الفصل ناجح. لكن أحمد طالب ومش ناجح."

    notes = reply_checks.notes("مين ناجح؟", reply)

    assert any(note["kind"] == "counterexample" for note in notes)


def test_end_to_end_a_reasoning_loop_is_logged_not_shown(monkeypatch, db_session_factory):
    reply = ("الاستعارة تشبيه حُذف أحد طرفيه. الاستعارة تشبيه حُذف أحد طرفيه. "
             "الاستعارة تشبيه حُذف أحد طرفيه.")
    client = _build_client(monkeypatch, db_session_factory, reply)
    response = client.post("/api/chat/stream", json={"message": "اشرح الاستعارة"})

    # الدوران مش بيغيّر الحكم، فمكانه السجل مش الشات.
    assert response.status_code == 200
    assert "بيكرر" not in response.text


def test_end_to_end_an_exception_in_the_reply_shows_a_note(monkeypatch, db_session_factory):
    client = _build_client(monkeypatch, db_session_factory,
                           "كل طالب في الفصل ناجح. لكن أحمد طالب ومش ناجح.")
    response = client.post("/api/chat/stream", json={"message": "مين ناجح؟"})

    assert response.status_code == 200
    assert "استثناء" in response.text


def _build_degraded_client(monkeypatch, db_session_factory, reply):
    """عميل بيجبر التدهور: سلسلة المزوّدين فاضية، فبيروح على الاحتياطي."""
    import asyncio
    import uuid
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app import api, model_registry, provider_quota, tool_intent
    from app.db import get_session
    from app.security import get_current_user

    class _Echo:
        async def stream(self, messages):
            yield reply

    async def _empty_chain(session, chain):
        return []

    monkeypatch.setattr(tool_intent, "handle", lambda text: asyncio.sleep(0, result=None))
    monkeypatch.setattr(tool_intent, "detect", lambda text: None)
    monkeypatch.setattr(provider_quota, "filter_chain", _empty_chain)
    monkeypatch.setattr(model_registry, "usable", lambda: [SimpleNamespace(key="fake")])
    monkeypatch.setattr(model_registry, "build", lambda entry: _Echo())
    monkeypatch.setattr(model_registry, "record", lambda *a, **k: None)

    app = FastAPI()
    app.include_router(api.router)
    owner = uuid.uuid4()

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    return TestClient(app, raise_server_exceptions=False)


def test_end_to_end_a_verification_claim_in_a_degraded_turn_is_corrected(
        monkeypatch, db_session_factory):
    client = _build_degraded_client(monkeypatch, db_session_factory,
                                    "راجعت الرد تاني وأتأكدت من الأرقام.")
    response = client.post("/api/chat/stream", json={"message": "احسب 2+2"})

    assert response.status_code == 200
    assert "مفيش مراجعة تانية" in response.text


def test_end_to_end_the_same_claim_in_a_normal_turn_is_left_alone(
        monkeypatch, db_session_factory):
    client = _build_client(monkeypatch, db_session_factory,
                           "راجعت الرد تاني وأتأكدت من الأرقام.")
    response = client.post("/api/chat/stream", json={"message": "احسب 2+2"})

    assert response.status_code == 200
    assert "مفيش مراجعة تانية" not in response.text


def test_end_to_end_at_most_two_verdict_changing_notes_are_shown(
        monkeypatch, db_session_factory):
    reply = ("H2 + O2 -> H2O. الطالبَ مبتدأ منصوب بالفتحة. "
             "كل طالب في الفصل ناجح. لكن أحمد طالب ومش ناجح. "
             "بما أن كل إنسان حيوان، إذن كل حيوان إنسان. "
             "والاحتمال = 1.4. و1/x صحيحة لكل قيمة x.")
    client = _build_client(monkeypatch, db_session_factory, reply)
    # السؤال فيه المعادلة عشان أرقام الرد تبقى من عند الطالب مش مخترعة.
    response = client.post("/api/chat/stream", json={
        "message": "وازن H2 + O2 -> H2O وأعرب الطالبُ مجتهدٌ ومين ناجح؟ "
                   "واحسب الاحتمال 1.4 وقيمة 1/x لكل x؟"})

    assert response.status_code == 200
    assert "مش متوازنة" in response.text       # الأولى بالأولوية (معادلة)
    assert "مستحيل" in response.text            # التانية (مجال الحل)
    assert "التعميم ناقص" not in response.text  # اتشالت للسجل
    assert "استثناء" not in response.text       # اتشالت للسجل


def test_end_to_end_an_impossible_value_shows_a_note(monkeypatch, db_session_factory):
    client = _build_client(monkeypatch, db_session_factory, "الاحتمال = 1.4.")
    response = client.post("/api/chat/stream", json={"message": "الاحتمال 1.4 صح؟"})

    assert response.status_code == 200
    assert "مستحيل" in response.text


def test_end_to_end_a_generalisation_that_breaks_at_zero_shows_a_note(
        monkeypatch, db_session_factory):
    client = _build_client(monkeypatch, db_session_factory,
                           "المعادلة 1/x صحيحة لكل قيمة x.")
    response = client.post("/api/chat/stream", json={"message": "1/x صحيحة لكل x؟"})

    assert response.status_code == 200
    assert "التعميم ناقص" in response.text


def test_the_depth_hint_reaches_the_model_for_a_subject_question(monkeypatch,
                                                                db_session_factory):
    client, provider = _build_client(monkeypatch, db_session_factory, "المساحة = 78.5.",
                                     with_provider=True)
    client.post("/api/chat/stream", json={"message": "احسب مساحة الدائرة نصف قطرها 5"})

    systems = [item["text"] for item in provider.seen[0] if item.get("role") == "system"]
    assert any("المادة: رياضيات" in text for text in systems)
