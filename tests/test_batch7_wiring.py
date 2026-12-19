"""الستة اللي كانوا مكتوبين ومش موصولين — التوصيل نفسه بيتفحص هنا."""

from pathlib import Path

from app.brain import reply_guard

API = Path(__file__).resolve().parent.parent / "app" / "api.py"


def test_the_chat_path_calls_the_reply_guard():
    source = API.read_text(encoding="utf-8")
    assert "reply_guard.sanitize(answer)" in source, "نداء التنقية اتشال من مسار الرد"
    assert "reply_guard.trim(answer" in source, "نداء وضع توفير البيانات اتشال"


def test_internal_error_details_never_reach_the_student():
    raw = ("حصل خطأ: Traceback (most recent call last):\n"
           '  File "/srv/app/api.py", line 42, in handler\n'
           "sqlalchemy.exc.OperationalError: connection at 0x7f3a2b")
    cleaned = reply_guard.sanitize(raw)
    assert cleaned["redacted"] is True
    for leak in ("Traceback", "/srv/app", "sqlalchemy", "0x7f3a"):
        assert leak not in cleaned["text"], leak


def test_a_clean_answer_is_left_alone():
    cleaned = reply_guard.sanitize("الوقت دلوقتي ٣:٢٠ بعد الظهر.")
    assert cleaned["redacted"] is False
    assert cleaned["text"] == "الوقت دلوقتي ٣:٢٠ بعد الظهر."


def test_data_saver_shortens_only_when_asked():
    long_text = "الجملة الأولى. الجملة التانية. الجملة التالتة. الجملة الرابعة. الجملة الخامسة."
    off = reply_guard.trim(long_text, False)
    on = reply_guard.trim(long_text, True)
    assert off["trimmed"] is False and off["text"] == long_text
    assert on["trimmed"] is True
    assert len(on["text"]) < len(long_text)


def test_saver_flag_comes_from_the_request_or_environment(monkeypatch):
    monkeypatch.delenv("KEMET_DATA_SAVER", raising=False)
    assert reply_guard.saver_enabled({"data_saver": True}) is True
    assert reply_guard.saver_enabled({}) is False
    monkeypatch.setenv("KEMET_DATA_SAVER", "1")
    assert reply_guard.saver_enabled({}) is True


def test_the_post_deploy_smoke_uses_the_real_decision_function():
    source = (Path(__file__).resolve().parent.parent / "scripts" /
              "post_deploy_smoke.py").read_text(encoding="utf-8")
    assert "post_deploy_integrity(" in source


def test_document_search_returns_a_citation_for_every_hit():
    """بند ١٩: الاستشهاد مربوط بنتائج البحث — الاختبار بيفشل لو النداء اتشال."""
    source = API.read_text(encoding="utf-8")
    assert "_document_citation(hit)" in source, "الاستشهاد اتشال من نتائج البحث"
    from app.api import _document_citation

    cited = _document_citation({"doc_id": "doc-1", "page": 12, "heading": "الدعامة"})
    assert cited["page"] == 12
    assert "صفحة 12" in cited["label"]
    assert "line" in cited["missing"] or cited["line"] is None
