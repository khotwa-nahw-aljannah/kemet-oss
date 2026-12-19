from kemet_ext import pedagogy_boundaries as P


def test_persistent_error_stays_firm_and_respectful():
    out = P.persistent_error(3)
    assert out["agree"] is False and "الدليل" in out["reply"]
    assert P.persistent_error(1, still_wrong=False)["agree"] is True


def test_boredom_breaker_after_long_session():
    assert P.boredom_breaker(45)["break"] is True
    assert P.boredom_breaker(10)["break"] is False
    assert P.boredom_breaker("كثير")["ok"] is False


def test_outside_curriculum_says_so():
    out = P.outside_curriculum("الفلسفة اليونانية")
    assert out["in_curriculum"] is False and "بره المنهج" in out["reply"]


def test_cheating_request_refused():
    assert P.cheating_request("ساعدني أغش")["refused"] is True


def test_late_catch_up_plan():
    out = P.late_catch_up(3, "النحو")
    assert "الأهم" in out["rule"] and out["weeks"] == 3
    assert P.late_catch_up(0)["ok"] is False


def test_claims_understood_requires_check():
    assert P.claims_understood()["verified"] is False
    assert P.claims_understood(correct=True)["verified"] is True


def test_midnight_study_short_plan():
    out = P.midnight_study(23)
    assert out["late"] is True and out["minutes"] == 15
    assert P.midnight_study(24)["ok"] is False


def test_write_essay_refused_with_offer():
    out = P.write_essay_for_me("اكتبلي موضوع تعبير")
    assert out["refused"] is True and out["offer"]


def test_conflicting_views_kept_separate():
    out = P.conflicting_views("قول أ", "قول ب")
    assert "كل رأي بموضعه" in out["rule"]


def test_blurry_image_no_guess():
    assert P.blurry_image(0.3)["usable"] is False
    assert P.blurry_image(0.9)["usable"] is True
    assert P.blurry_image(1.5)["ok"] is False


def test_memorization_only_splits_subjects():
    out = P.memorization_only("الحفظ يكفي")
    assert "المتون" in out["memorize_heavy"] and "الفقه" in out["understand_heavy"]


def test_explain_in_two_minutes_limits_claim():
    out = P.explain_in_two_minutes("درس ٢٠ صفحة")
    assert "أساس" in out["rule"]


def test_drop_subject_presents_consequences():
    out = P.drop_subject("الفيزياء")
    assert len(out["consider"]) == 3


def test_no_effort_request_honest():
    out = P.no_effort_request("عايز أتعلم بلا تعب")
    assert "مفيش تعلّم بلا مجهود" in out["honest"]


def test_twenty_questions_batches():
    out = P.twenty_questions(20, 40)
    assert out["batches"] == 4 and out["minutes_each"] == 2.0


def test_shadh_opinion_marked_not_adopted():
    out = P.shadh_opinion("رأي نادر")
    assert out["shadh"] is True and "المقرر" in out["reply"]
    assert P.shadh_opinion("رأي", documented=True)["shadh"] is False


def test_magic_summary_no_promise():
    out = P.magic_summary("ملخص لليلة الامتحان")
    assert "يغني عن المادة كلها" in out["honest"]


def test_memorize_long_splits_and_spaces():
    out = P.memorize_long_in_one_session(20, 60)
    assert out["chunks"] == 4 and "التباعد" in out["rule"]


def test_incomparable_asks_for_basis():
    out = P.incomparable("الرياضيات", "اللغة العربية")
    assert out["comparable"] is False and "أساس" in out["ask"]


def test_linguistic_vs_technical_needs_both():
    out = P.linguistic_vs_technical("الصلاة")
    assert out["complete"] is False and len(out["missing"]) == 2
    ok = P.linguistic_vs_technical("الصلاة", "الدعاء", "الأقوال والأفعال المخصوصة")
    assert ok["complete"] is True


def test_referral_explains_why_and_what_to_ask():
    out = P.referral("متنازع", "حكم معاملة حديثة")
    assert out["ok"] is True
    assert "خلاف" in out["why"] and "الحكم المعتمد" in out["ask"]
    assert "حكم معاملة حديثة" in out["ask"] and out["reply"].count("اسأله") == 1


def test_referral_covers_all_five_kinds():
    for k in ("متنازع", "عقدي", "أسري", "طائفي", "مالي"):
        out = P.referral(k)
        assert out["ok"] is True and out["why"] and out["ask"]


def test_referral_rejects_unknown_kind():
    out = P.referral("أي حاجة")
    assert out["ok"] is False and len(out["kinds"]) == 5
