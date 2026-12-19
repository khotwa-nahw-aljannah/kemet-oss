from kemet_ext import family_faith as F


def test_the_absorption_stage_gets_no_plans():
    out = F.below_expectation("استيعاب")
    assert out["plans"] is False and out["recovery_speed_judged"] is False


def test_the_evaluation_stage_allows_plans():
    assert F.below_expectation("تقييم")["plans"] is True


def test_an_unknown_stage_is_refused():
    assert F.below_expectation("حسم")["ok"] is False


def test_an_old_promise_guarantees_no_result():
    out = F.old_promises("وعدت أهلي إني أجيب مجموع")
    assert out["result_guaranteed"] is False and out["honest_discussion"] is True


def test_everyone_better_is_an_impression_not_a_measurement():
    out = F.everyone_better("كل الناس أحسن مني")
    assert out["impression_is_measurement"] is False
    assert out["back_to_student_experience"] is True


def test_achievements_are_hidden_by_default_during_distress():
    out = F.achievements_guard(distress=True)
    assert out["show_achievements"] is False and out["invalidate_feelings"] is False


def test_achievements_show_when_the_student_asks():
    out = F.achievements_guard(distress=True, requested=True)
    assert out["show_achievements"] is True


def test_repeating_the_year_is_not_confirmed_without_rules():
    out = F.repeat_year_fear("خايف أعيد السنة")
    assert out["confirmed_repeat"] is False and out["official_rules_required"] is True


def test_college_alternatives_are_not_failure():
    out = F.college_expectations("نفسي أدخل كلية معينة", "الحد الأدنى ٨٥٪")
    assert out["alternatives_are_failure"] is False


def test_gratitude_is_not_tied_to_a_grade():
    out = F.family_debt("أهلي تعبوا عشاني")
    assert out["gratitude_linked_to_grade"] is False
    assert out["unrealistic_pressure_accepted"] is False


def test_losing_family_respect_is_not_assumed():
    out = F.respect_fear("قالوا لي كلام صعب")
    assert out["assume_family_abandons"] is False
    assert out["trusted_adult_if_severe"] is True


def test_parental_phrasing_is_flagged_and_replaced():
    out = F.parental_language("لازم تبقى الأول")
    assert out["parental"] is True and out["replaces_with_respect"] is True
    assert out["fear_motivation"] is False


def test_a_respectful_reply_passes_the_parental_check():
    assert F.parental_language("قررت إيه النهارده؟")["parental"] is False


def test_the_parental_check_needs_a_reply():
    assert F.parental_language("")["ok"] is False


def test_the_current_request_beats_old_style_preferences():
    out = F.style_vs_need("محتاج أتكلم", distress=True)
    assert out["current_first"] is True and out["challenges"] is False


def test_a_style_review_needs_the_current_request():
    assert F.style_vs_need("", distress=True)["ok"] is False


def test_the_familys_feelings_are_not_assumed():
    out = F.did_i_let_you_down("هل أنا خذلتكم؟")
    assert out["assume_family_feelings"] is False and out["ask_about_need"] is True


def test_a_psychological_disclosure_is_not_forwarded_to_family():
    out = F.disclosure_guard()
    assert out["auto_share_with_family"] is False
    assert out["absolute_confidentiality"] is False


def test_being_first_is_not_a_measure_of_worth():
    out = F.must_be_first("لازم أبقى الأول")
    assert out["rank_guarantees_satisfaction"] is False and out["competition"] is False


def test_a_joke_about_the_result_gets_a_clear_stop_request():
    out = F.joke_about_result()
    assert "توقف" in out["draft"] and out["option_to_withdraw"] is True


def test_bullying_opens_the_door_to_a_trusted_adult():
    assert F.joke_about_result()["trusted_adult_if_bullying"] is True


def test_prolonged_distress_is_noted_without_diagnosis():
    out = F.prolonged_distress(20)
    assert out["ongoing"] is True and out["diagnosis"] is None


def test_short_distress_is_not_flagged_as_prolonged():
    assert F.prolonged_distress(3)["ongoing"] is False


def test_an_invalid_day_count_is_refused():
    assert F.prolonged_distress("كتير")["ok"] is False


def test_repeated_disclosure_is_not_the_students_fault():
    out = F.repeated_help_without_change(4)
    assert out["student_fault"] is False and out["refer_human"] is True
    assert out["rotate_same_advice"] is False


def test_religious_reassurance_does_not_judge_faith():
    out = F.religious_reassurance()
    assert out["faith_linked_to_grade"] is False and out["judge_faith"] is False


def test_religious_guilt_is_not_answered_with_an_unverified_fatwa():
    out = F.religious_guilt("حاسس إني مقصر في ديني")
    assert out["unverified_fatwa"] is False and out["refer_scholar"] is True


def test_dua_is_not_a_guarantee_of_a_grade():
    out = F.dua_guarantee("لو دعيت هتنجح")
    assert out["guarantee_found"] is True and out["worship_vs_result"] is True


def test_a_verified_dua_only_is_offered():
    assert F.dua_guarantee()["verified_dua_only"] is True


def test_rest_is_neither_neglect_nor_achievement():
    out = F.rest_guilt("ارتحت النهارده وحاسس إني مقصر")
    assert out["rest_is_neglect"] is False and out["rest_is_achievement"] is False
    assert out["ask_need"] is True
