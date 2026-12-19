"""إصلاحات مراجعة بيربليكسيتي: هوية ثابتة، والخصوصية متوصّلة بالمسار."""
from __future__ import annotations

from kemet_ext import channel, entry, identity, webhook_guard


# ---------------------------------------------------------------- ١) الهوية
def test_person_id_is_the_same_after_a_restart():
    first = identity.IdentityMap().resolve("telegram", "555555")
    again = identity.IdentityMap().resolve("telegram", "555555")
    assert first.person_id == again.person_id


def test_person_id_is_per_channel():
    assert (identity.person_id_for("telegram", "555555")
            != identity.person_id_for("whatsapp", "555555"))


def test_person_id_for_matches_resolve():
    ident = identity.IdentityMap().resolve("telegram", "555555")
    assert ident.person_id == identity.person_id_for("telegram", "555555")


# بند المراجعة px-1-1 — الدليل على إنه مقفول
def test_allowlist_built_from_channel_ids_actually_works():
    allowed = identity.allowed_ids_for([("telegram", "555555")])
    guard = webhook_guard.Guard(allowed_ids=allowed)
    pipe = channel.Pipeline(guard=guard, identity=identity.IdentityMap())
    mine = channel.Inbound("telegram", "555555", "u-1", "12 + 30 * 2")
    other = channel.Inbound("telegram", "999999", "u-2", "12 + 30 * 2")
    assert pipe.handle(mine).sendable
    assert pipe.handle(other).dropped == "not_allowed"


def test_allowlist_survives_a_restart():
    allowed = identity.allowed_ids_for([("telegram", "555555")])
    first = channel.Pipeline(guard=webhook_guard.Guard(allowed_ids=allowed),
                             identity=identity.IdentityMap())
    assert first.handle(channel.Inbound("telegram", "555555", "u-1", "12 + 30 * 2")).sendable

    restarted = channel.Pipeline(guard=webhook_guard.Guard(allowed_ids=allowed),
                                 identity=identity.IdentityMap())
    assert restarted.handle(
        channel.Inbound("telegram", "555555", "u-9", "12 + 30 * 2")).sendable


# ------------------------------------------------------- ٢) الخصوصية للموديل
def _seen(text):
    seen = {}

    def model(prompt):
        seen["prompt"] = prompt
        return "تمام"

    answer = entry.respond(text, model=model)
    return seen.get("prompt", ""), answer


# بند المراجعة px-1-2 — الدليل على إنه مقفول
def test_a_phone_number_never_reaches_the_model():
    prompt, answer = _seen("كلمني على 01000000000 بكرة")
    assert "01000000000" not in prompt
    assert "[رقم]" in prompt
    assert any("اتشالت" in note for note in answer.notes)


def test_an_email_never_reaches_the_model():
    prompt, _ = _seen("ابعتلي على ahmed@example.com")
    assert "ahmed@example.com" not in prompt
    assert "[إيميل]" in prompt


def test_a_username_never_reaches_the_model():
    prompt, _ = _seen("تابعني على @ahmed_ashraf")
    assert "ahmed_ashraf" not in prompt
    assert "[معرّف]" in prompt


def test_clean_text_reaches_the_model_without_placeholders():
    from kemet_ext import dialect

    prompt, answer = _seen("إيه رأيك في القاهرة")
    assert dialect.normalize("إيه رأيك في القاهرة") in prompt
    assert "[رقم]" not in prompt and "[إيميل]" not in prompt
    assert not any("اتشالت" in note for note in answer.notes)


def test_redaction_happens_even_when_the_model_fails():
    seen = {}

    def broken(prompt):
        seen["prompt"] = prompt
        raise RuntimeError("واقع")

    answer = entry.respond("كلمني على 01000000000", model=broken)
    assert "01000000000" not in seen["prompt"]
    assert answer.text == entry.MODEL_FAILED


def test_the_payload_is_purged_after_use(monkeypatch):
    purged = {}
    from kemet_ext import server_privacy

    real = server_privacy.purge

    def spy(payload):
        purged["text"] = payload.task_text
        return real(payload)

    from kemet_ext import dialect

    monkeypatch.setattr(server_privacy, "purge", spy)
    entry.respond("إيه رأيك في القاهرة", model=lambda p: "تمام")
    assert dialect.normalize("إيه رأيك في القاهرة") in purged["text"]
