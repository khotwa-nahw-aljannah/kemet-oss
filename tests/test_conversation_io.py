import json

from kemet_ext import conversation_io as C

MSGS = [{"from": "أنت", "text": "إعراب العلم نور", "at": "10:00"},
        {"from": "كيميت", "text": "العلم: مبتدأ مرفوع", "at": "10:01"}]


def test_export_roundtrip():
    out = C.export_conversation(MSGS, "2026-12-14")
    assert out["ok"] is True and out["count"] == 2
    back = C.import_conversation(out["text"])
    assert back["ok"] is True and back["count"] == 2
    assert back["messages"][0]["text"] == "إعراب العلم نور"


def test_export_refuses_empty():
    assert C.export_conversation([])["ok"] is False
    assert C.export_conversation([{"from": "أ", "text": " "}])["ok"] is False


def test_import_refuses_bad_json_and_missing_version():
    assert C.import_conversation("مش JSON")["ok"] is False
    assert C.import_conversation({"messages": MSGS})["ok"] is False
    assert C.import_conversation({"version": 1, "messages": []})["ok"] is False


def test_import_refuses_future_version():
    out = C.import_conversation({"version": 9, "messages": MSGS})
    assert out["ok"] is False and out["blocked"] is True


def test_import_dedupes():
    payload = {"version": 1, "messages": MSGS + [MSGS[0]]}
    out = C.import_conversation(json.dumps(payload, ensure_ascii=False))
    assert out["count"] == 2 and out["skipped"] == 1


def test_import_rejects_bad_message_shape():
    assert C.import_conversation({"version": 1, "messages": ["نص"]})["ok"] is False
    assert C.import_conversation({"version": 1, "messages": [{"from": "أ", "text": ""}]})["ok"] is False


def test_merge_adds_only_new():
    out = C.merge_conversations(MSGS, [MSGS[1], {"from": "أنت", "text": "سؤال تاني", "at": "10:05"}])
    assert out["ok"] is True and out["added"] == 1
    assert len(out["messages"]) == 3


def test_merge_reports_bad_incoming():
    assert C.merge_conversations(MSGS, [])["ok"] is False


def test_plain_text():
    out = C.to_plain_text(MSGS)
    assert out["text"].startswith("[10:00] أنت:")
    assert C.to_plain_text([])["ok"] is False
