from kemet_ext import subject_levels as S


def test_a_law_is_taught_by_meaning_condition_then_substitution():
    out = S.law_levels("قانون أوم", "الجهد = التيار × المقاومة", "ثبات الحرارة", "تعويض ٢ و٣")
    assert out["order"] == ["معنى", "شرط", "تطبيق"]


def test_a_law_without_its_symbols_is_refused():
    out = S.law_levels("قانون", "", "شرط", "تطبيق")
    assert out["ok"] is False and out["missing"] == ["رموز"]


def test_a_law_without_its_conditions_is_refused():
    out = S.law_levels("قانون", "رموز", "", "تطبيق")
    assert out["ok"] is False and out["missing"] == ["شرط"]


def test_a_sarf_lesson_starts_with_the_metre():
    out = S.sarf_levels("مفعول", "كتب ← مكتوب", "زيادة الواو")
    assert out["order"] == ["ميزان", "تغيير", "تعليل"]


def test_a_sarf_lesson_needs_its_metre():
    assert S.sarf_levels("", "تغيير", "تعليل")["ok"] is False


def test_a_sarf_lesson_needs_its_reason():
    out = S.sarf_levels("مفعول", "تغيير", "")
    assert out["ok"] is False and out["missing"] == ["تعليل"]


def test_a_balagha_lesson_layers_style_purpose_effect():
    out = S.balagha_levels("استفهام", "الإنكار", "تقوية المعنى")
    assert set(out["levels"]) == {"أسلوب", "غرض", "أثر"}


def test_a_balagha_lesson_needs_its_style():
    assert S.balagha_levels("", "غرض", "أثر")["ok"] is False


def test_the_switch_hint_offers_three_choices():
    out = S.switch_hint()
    assert out["options"] == ["أبسط", "أعمق", "تطبيق"] and "أبسط" in out["text"]


def test_switching_returns_the_same_idea_without_a_preamble():
    out = S.switch_level("الشرح الحالي", "أبسط")
    assert out["level"] == "أبسط" and out["preamble"] == "" and out["text"] == "الشرح الحالي"


def test_an_unknown_switch_choice_is_refused():
    assert S.switch_level("شرح", "أطول")["ok"] is False


def test_switching_needs_a_lesson_text():
    assert S.switch_level("", "أعمق")["ok"] is False
