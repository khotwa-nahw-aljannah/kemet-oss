from kemet_ext import image_legibility as I


def test_an_unreadable_image_is_refused_with_the_unclear_part_named():
    out = I.honest_refusal("الأس الصغير فوق السين")
    assert out["cannot_read"] is True and out["unclear_part"] == "الأس الصغير فوق السين"
    assert out["guess"] is False and out["no_invention"] is True


def test_the_refusal_offers_a_concrete_next_step():
    out = I.honest_refusal("الحاشية", "كتابة الحاشية نصًا")
    assert out["needed"] == "كتابة الحاشية نصًا"


def test_a_refusal_without_a_named_part_is_refused():
    assert I.honest_refusal("")["ok"] is False


def test_clear_and_unclear_parts_are_separated():
    out = I.split_clear_and_unclear(["المتن"], ["الحاشية الصغيرة"])
    assert out["clear"] == ["المتن"] and out["unclear"] == ["الحاشية الصغيرة"]
    assert out["retake_only_unclear"] is True


def test_a_fully_read_image_allows_a_full_judgement():
    out = I.split_clear_and_unclear(["كل النص"], [])
    assert out["full_judgement"] is True


def test_splitting_nothing_is_refused():
    assert I.split_clear_and_unclear([], [])["ok"] is False


def test_a_retake_is_asked_with_the_exact_problem():
    out = I.retake_instructions("انعكاس على يمين الصفحة")
    assert out["ask_retake"] is True and out["problem"] == "انعكاس على يمين الصفحة"


def test_retake_guidance_needs_the_problem():
    assert I.retake_instructions("")["ok"] is False


def test_an_unclear_symbol_stops_the_calculation():
    out = I.no_guess_math("الرمز بين ٢ و٣")
    assert out["stop_calculation"] is True and out["confirm_by"] == "نصًا"


def test_stopping_needs_the_unclear_symbol():
    assert I.no_guess_math("")["ok"] is False


def test_the_core_element_is_kept_and_side_details_split_off():
    out = I.core_vs_detail("السهم الرئيسي", ["أسماء صغيرة", "إطار"])
    assert out["core"] == "السهم الرئيسي" and out["side_details"] == ["أسماء صغيرة", "إطار"]
    assert out["idea_first"] is True


def test_separating_the_core_needs_a_core():
    assert I.core_vs_detail("")["ok"] is False


def test_a_clear_image_is_used():
    out = I.image_usefulness("واضحة", "سؤال الفهم")
    assert out["use_image"] is True and out["offer_text_explanation"] is False


def test_a_confusing_image_gets_a_text_explanation_instead():
    out = I.image_usefulness("مشتتة")
    assert out["offer_text_explanation"] is True and out["fallback"] == "شرح نصي مباشر"


def test_an_ambiguous_image_offers_an_example():
    out = I.image_usefulness("ملتبسة", "", "مثال أبسط")
    assert out["fallback"] == "مثال أبسط"


def test_an_unknown_clarity_verdict_is_refused():
    assert I.image_usefulness("جميلة")["ok"] is False


def test_an_analogy_keeps_its_true_point_of_similarity():
    out = I.analogy_limits("الماء ينتقل من الأعلى للأدنى")
    assert out["warn_beyond"] is True and out["ask_distinguishing_mark"] is True


def test_an_analogy_records_where_it_overreaches():
    out = I.analogy_limits("انتقال الطاقة", "أن الكهرباء سائل")
    assert out["overreach"] == "أن الكهرباء سائل"


def test_an_analogy_needs_its_similarity():
    assert I.analogy_limits("")["ok"] is False


def test_a_cropped_image_gives_no_partial_answer():
    out = I.cropped_warning("نصف المسألة", "المطلوب في السطر الأخير")
    assert out["partial_answer"] is False and out["wait"] is True


def test_a_crop_warning_needs_both_sides():
    assert I.cropped_warning("نصف المسألة", "")["ok"] is False


def test_the_applied_drawing_is_the_simple_idea_plus_givens():
    out = I.same_idea_levels("دائرة بسيطة", "دائرة بأرقام وقطر")
    assert out["same_idea"] is True and out["added_givens"] is True


def test_comparing_drawing_levels_needs_both():
    assert I.same_idea_levels("دائرة", "")["ok"] is False


def test_rotating_the_view_tests_the_idea_not_memory():
    out = I.rotate_view("لو دار الشكل ربع دورة، ماذا يبقى صحيحًا؟")
    assert out["change_view"] is True and out["not_memorisation"] is True


def test_rotating_needs_a_question():
    assert I.rotate_view("")["ok"] is False
