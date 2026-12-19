import importlib.util
import pathlib
import sys

SPEC = importlib.util.spec_from_file_location(
    "live_stream_check", pathlib.Path(__file__).resolve().parent.parent / "scripts" / "live_stream_check.py")
live = importlib.util.module_from_spec(SPEC)
sys.modules["live_stream_check"] = live
SPEC.loader.exec_module(live)


def test_check_reports_a_missing_token(monkeypatch):
    monkeypatch.delenv(live.ENV, raising=False)
    assert live.check() == 1


def test_check_accepts_a_well_formed_token(monkeypatch):
    monkeypatch.setenv(live.ENV, "123456:AAExampleTokenValue")
    assert live.check() == 0


def test_check_rejects_a_value_that_is_not_a_token(monkeypatch):
    monkeypatch.setenv(live.ENV, "not-a-token")
    assert live.check() == 1


def test_nothing_is_sent_without_yes(monkeypatch):
    monkeypatch.delenv(live.ENV, raising=False)
    assert live.main(["--to", "1553990478"]) == 2


def test_a_dry_run_sends_nothing(monkeypatch, capsys):
    monkeypatch.setenv(live.ENV, "1:AAx")
    assert live.main(["--to", "1553990478", "--yes", "--dry"]) == 0
    assert "بروفة" in capsys.readouterr().out


def test_a_missing_token_stops_the_real_run(monkeypatch):
    monkeypatch.delenv(live.ENV, raising=False)
    assert live.run("1553990478", "نص") == 1


def test_a_long_text_opens_a_second_message(monkeypatch, capsys):
    monkeypatch.setenv(live.ENV, "1:AAx")
    sends = {"n": 0}

    def fake_call(method, token, params, timeout=20):
        if method == "sendMessage":
            sends["n"] += 1
            return {"ok": True, "result": {"message_id": 100 + sends["n"]}}
        return {"ok": True}

    monkeypatch.setattr(live, "_call", fake_call)
    long_text = " ".join(["جملة طويلة للاختبار."] * 400)
    code = live.run("1553990478", long_text)
    assert sends["n"] >= 2, "الرد الطويل لازم يفتح رسالة تانية"
    assert "عدد الرسايل" in capsys.readouterr().out


def test_the_stream_sends_once_then_edits(monkeypatch, capsys):
    monkeypatch.setenv(live.ENV, "1:AAx")
    calls = {"send": 0, "edit": 0, "last": ""}

    def fake_call(method, token, params, timeout=20):
        if method == "sendMessage":
            calls["send"] += 1
            return {"ok": True, "result": {"message_id": 77}}
        calls["edit"] += 1
        calls["last"] = params["text"]
        return {"ok": True}

    monkeypatch.setattr(live, "_call", fake_call)
    code = live.run("1553990478", live.SAMPLE)
    out = capsys.readouterr().out
    assert code == 0
    assert calls["send"] == 1 and calls["edit"] >= 1
    assert "message_id: 77" in out and "عدد التحويلات" in out


def test_an_api_refusal_is_reported_with_its_reason(monkeypatch, capsys):
    monkeypatch.setenv(live.ENV, "1:AAx")

    def fake_call(method, token, params, timeout=20):
        return {"ok": False, "description": "Forbidden: bot was blocked by the user"}

    monkeypatch.setattr(live, "_call", fake_call)
    assert live.run("1553990478", live.SAMPLE) == 1
    assert "bot was blocked" in capsys.readouterr().out
