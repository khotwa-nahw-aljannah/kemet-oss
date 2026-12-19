from pathlib import Path

from app.brain import identity


def test_system_message_is_single_and_stable():
    first = identity.system_message()
    assert first == identity.system_message()
    assert first["role"] == "system"
    assert len(first["text"]) > 400


def test_identity_carries_the_ten_rules():
    text = identity.system_message()["text"]
    for marker in ("أرقام مش كلام", "صحّح بالاسم", "بوابة قبول", "قرار واحد",
                   "سؤال توضيحي", "٨٠٠ كلمة", "مبادرة", "ذاكرتك", "الاستشهاد",
                   "متقولش إنك عملت حاجة ما عملتهاش"):
        assert marker in text


def test_chat_path_uses_the_single_identity():
    api = (Path(__file__).resolve().parent.parent / "app" / "api.py").read_text(encoding="utf-8")
    assert "identity.system_message()" in api
