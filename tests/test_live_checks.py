from kemet_ext import live_checks as L
from kemet_ext.websearch import Outcome, Result


def _out(*pairs, ok=True, reason=""):
    return Outcome(ok=ok, results=[Result(t, u, s, "wikipedia-ar") for t, u, s in pairs],
                   used=("wikipedia-ar",) if ok else (), reason=reason)


def test_quick_verify_without_search_does_not_claim_false():
    out = L.quick_verify("الماء طهور", _out(ok=False, reason="مفيش اتصال بالشبكة"))
    assert out["verified"] is False and out["searched"] is False
    assert "مش هقول إن المعلومة غلط" in out["verdict"]


def test_quick_verify_empty_results():
    out = L.quick_verify("الماء طهور", _out())
    assert out["searched"] is True and out["verified"] is False


def test_quick_verify_supported_claim():
    out = L.quick_verify("الوضوء طهارة بالماء",
                         _out(("الوضوء", "https://ar.wikipedia.org/w", "الوضوء طهارة بالماء")))
    assert out["verified"] is True and out["matches"]


def test_quick_verify_unsupported_claim():
    out = L.quick_verify("القمر مصنوع من جبن",
                         _out(("الوضوء", "https://ar.wikipedia.org/w", "الوضوء طهارة")))
    assert out["verified"] is False


def test_quick_verify_needs_claim():
    assert L.quick_verify("", _out())["ok"] is False


def test_compare_current_marks_unknown_cells():
    a = _out(("بايثون", "https://x/1", "لغة برمجة"))
    b = _out()
    out = L.compare_current("بايثون", "جوليا", ["لغة برمجة", "سرعة"], [a, b])
    assert out["ok"] is True
    assert out["rows"][0]["cells"][0]["evidence"] == "https://x/1"
    assert out["rows"][0]["cells"][1]["value"] == "مش متأكد"


def test_compare_current_requires_two_outcomes():
    assert L.compare_current("أ", "ب", ["س"], [_out()])["ok"] is False
    assert L.compare_current("أ", "ب", [], [_out(), _out()])["ok"] is False
