"""سجل المصادر: كل ادعاء منهجي وراه مصدر أو تصريح صريح."""
import pytest

from app.brain import source_register as register


def test_a_hit_becomes_a_full_entry_and_the_missing_fields_are_named():
    entry = register.entry_from_hit({"source_name": "كتاب المرشد", "page": 20})

    assert entry["book"] == "كتاب المرشد" and entry["page"] == 20
    assert "الصف" in entry["missing"] and "الوحدة" in entry["missing"]


def test_a_curriculum_claim_with_no_source_is_unsupported():
    out = register.build("الكتاب بيقول في ص ٢٠ إن الوصال مكروه.", [])

    assert out["has_claim"] is True and out["unsupported"] is True
    assert "مالقيتش مصدر موثوق" in out["line"]


def test_a_curriculum_claim_with_a_source_is_supported():
    out = register.build("في ص ٢٠ من الكتاب: الوصال مكروه.",
                         [{"source_name": "كتاب المرشد", "page": 20, "grade": "٢ ثانوي"}])

    assert out["unsupported"] is False
    assert "المصدر: كتاب المرشد" in register.describe(out)
    assert "ص20" in register.describe(out)


def test_a_reply_without_curriculum_claims_needs_no_source():
    out = register.build("المجموع ٤٥.", [])

    assert out["has_claim"] is False and out["unsupported"] is False


def test_the_statement_is_explicit_when_there_is_no_source_at_all():
    assert "مالقيتش مصدر موثوق" in register.describe(register.build("ص ٥", []))


def test_the_claim_patterns_cover_real_phrasings():
    for text in ("ص ٢٠", "صفحة 12", "المنهج بيقول", "في المقرر", "الملزمة"):
        assert register.has_curriculum_claim(text) is True
    assert register.has_curriculum_claim("الجواب ٤٥") is False


def test_end_to_end_an_unsourced_curriculum_claim_says_so(monkeypatch, db_session_factory):
    from app.brain import rag_chat
    from tests.test_reply_checks import _build_client

    async def _no_hits(session, text):
        return []

    # بنجبر «مفيش نص من المنهج» عشان الحالة تبقى هي الحالة المقصودة.
    monkeypatch.setattr(rag_chat, "retrieve", _no_hits)
    client = _build_client(monkeypatch, db_session_factory,
                           "الكتاب بيقول في ص ٢٠ إن الوصال مكروه.")
    response = client.post("/api/chat/stream",
                           json={"message": "الوصال في الصوم حكمه إيه في المنهج؟"})

    assert response.status_code == 200
    assert "مالقيتش مصدر موثوق" in response.text
