from kemet_ext import claim_verification as C


def test_exception():
    assert C.explicit_exception("قاعدة", [])["constrained"] is False
    out = C.explicit_exception("قاعدة", ["إلا في كذا"])
    assert out["constrained"] is True and out["exceptions"] == ["إلا في كذا"]
    assert C.explicit_exception("", [])["ok"] is False


def test_second_source():
    assert C.second_source("ادعاء", ["أ"])["repeatable"] is False
    assert C.second_source("ادعاء", ["أ", "ب"])["repeatable"] is True
    assert C.second_source("", [])["ok"] is False


def test_cause_effect():
    assert C.cause_effect_clarity("أ", "ب", True)["ok"] is True
    assert C.cause_effect_clarity("أ", "ب", False)["ok"] is False
    assert C.cause_effect_clarity("", "ب", True)["ok"] is False


def test_branching_cases():
    assert len(C.branching_cases(["حالة١", "حالة٢"])["cases"]) == 2
    assert C.branching_cases(["حالة١"])["verdict"].startswith("حالة واحدة")
    assert C.branching_cases([])["ok"] is False


def test_language_quality():
    assert C.language_quality(1, 1000)["ok"] is True
    assert C.language_quality(50, 1000)["ok"] is False
    assert C.language_quality(1, 0)["ok"] is False


def test_source_style():
    assert C.source_style_kind("تعليمي")["ok"] is True
    assert "يتحقق" in C.source_style_kind("خبري")["use"]
    assert C.source_style_kind("غامض")["ok"] is False


def test_numbers_support():
    assert C.numbers_support("ادعاء", [])["ok"] is False
    assert C.numbers_support("ادعاء", ["٤٠%"])["ok"] is True
    assert C.numbers_support("", ["٤٠%"])["ok"] is False


def test_mixed_comments():
    assert C.mixed_comments([])["mixed"] is False
    out = C.mixed_comments(["رأي قارئ"])
    assert out["mixed"] is True and out["comments"] == ["رأي قارئ"]


def test_disclaimer():
    assert C.disclaimer_check("محتوى تجريبي")["disclaimer"] is True
    assert C.disclaimer_check("مقال عادي")["disclaimer"] is False
    assert C.disclaimer_check("")["ok"] is False


def test_page_terms():
    assert C.page_term_consistency(["مصطلح", "مصطلحات"])["ok"] is False
    assert C.page_term_consistency(["بيت", "شمس"])["ok"] is True
    assert C.page_term_consistency(["بيت"])["ok"] is False


def test_secrecy():
    assert C.secrecy_appeal("معلومة مسربة")["ok"] is False
    assert C.secrecy_appeal("معلومة عادية")["ok"] is True
    assert C.secrecy_appeal("")["ok"] is False


def test_price_and_sports():
    assert C.price_claim("السعر ٥٠", official_source=True)["verified"] is True
    assert C.price_claim("السعر ٥٠")["verified"] is False
    assert C.sports_claim("فاز أ", official=True)["verified"] is True
    assert C.sports_claim("فاز أ")["verified"] is False


def test_occasion_rumor():
    out = C.occasion_rumor("ظاهرة", "خسوف")
    assert out["linked_to"] == "خسوف"
    assert C.occasion_rumor("")["ok"] is False


def test_probability_vs_rule():
    assert C.probability_vs_rule("عبارة", True)["kind"] == "قاعدة"
    assert C.probability_vs_rule("عبارة", False)["kind"] == "احتمال"
    assert C.probability_vs_rule("", True)["ok"] is False


def test_close_options():
    assert C.close_options(["أ", "ب"])["certainty"] == "منخفض"
    assert C.close_options(["أ"])["ok"] is False


def test_time_context():
    assert C.time_context("معلومة", False)["dated"] is False
    assert C.time_context("معلومة", True)["dated"] is True
    assert C.time_context("", True)["ok"] is False


def test_snippet_insufficient():
    assert C.snippet_insufficient(["مقتطف"])["sufficient"] is False
    assert C.snippet_insufficient(["أ", "ب"])["sufficient"] is True
    assert C.snippet_insufficient([])["ok"] is False


def test_uncertainty_and_limits():
    assert "مش متأكد" in C.uncertainty_framing()["message"]
    out = C.limits_close(["مصدر"], ["سعر"])
    assert out["checked"] == ["مصدر"] and out["unchecked"] == ["سعر"]
    assert C.limits_close([], [])["ok"] is False


def test_biological_number():
    assert C.biological_number(37, 35, 40)["ok"] is True
    assert C.biological_number(60, 35, 40)["ok"] is False
    assert C.biological_number(1, 40, 35)["ok"] is False


def test_percentage():
    out = C.percentage_check(25, 100, 25)
    assert out["ok"] is True and out["actual"] == 25.0
    assert C.percentage_check(25, 100, 40)["ok"] is False
    assert C.percentage_check(1, 0, 5)["ok"] is False


def test_common_error():
    assert C.common_error_check("نحو")["errors"] == []
    assert C.common_error_check("نحو", ["خلط"])["errors"] == ["خلط"]
    assert C.common_error_check("")["ok"] is False


def test_confidence_split():
    out = C.confidence_split([{"text": "أ", "confirmed": True}, {"text": "ب", "confirmed": False}])
    assert out["confirmed"] == ["أ"] and out["pending"] == ["ب"]
    assert C.confidence_split([])["ok"] is False


def test_variable_relation():
    assert C.variable_relation("طردية", True)["ok"] is True
    assert C.variable_relation("طردية", False)["ok"] is False
    assert C.variable_relation("غريبة", True)["ok"] is False


def test_single_experience():
    assert C.single_experience("تجربة شخصية")["warning"] is True
    assert C.single_experience("دراسة")["ok"] is True
