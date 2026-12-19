from kemet_ext import support_quality as Q


def test_exaggerated_wording_is_flagged():
    out = Q.exaggeration_check("ده فشل ذريع ومصيرك اتحدد")
    assert out["exaggerated"] is True and out["keeps_information"] is True


def test_a_realistic_reply_passes_the_exaggeration_check():
    assert Q.exaggeration_check("النتيجة أقل من اللي توقعته")["exaggerated"] is False


def test_the_check_needs_a_reply():
    assert Q.exaggeration_check("")["ok"] is False


def test_motivational_comparisons_are_flagged():
    out = Q.motivational_comparison("زي فلان اللي نجح")
    assert out["comparison_found"] is True and out["replace_with_neutral"] is True


def test_a_neutral_encouragement_passes():
    assert Q.motivational_comparison("خطوتك الجاية واضحة")["comparison_found"] is False


def test_numeric_expectations_are_off_during_distress():
    out = Q.numeric_expectation(distress=True)
    assert out["show_estimate"] is False


def test_an_expectation_can_be_shown_on_request_without_distress():
    assert Q.numeric_expectation(False, requested=True)["show_estimate"] is True


def test_old_memories_need_consent():
    out = Q.emotional_memory("موقف قديم")
    assert out["consent_required"] is True and out["consent"] is False
    assert out["embarrassing_recall"] is False


def test_comparison_with_the_previous_self_never_blames():
    out = Q.previous_self_comparison("أداؤك في النحو اتحسن")
    assert out["uses_past_to_blame"] is False and out["specific_performance_only"] is True


def test_a_reply_that_increased_discomfort_is_logged():
    out = Q.discomfort_signal("الكلام ده ضايقني")
    assert out["discomfort"] is True and out["adjust_next_tone"] is True


def test_a_normal_reply_is_not_logged():
    assert Q.discomfort_signal("تمام")["discomfort"] is False


def test_listening_quality_is_hedged():
    out = Q.listening_quality("يبدو أنك تقصد إنك متوتر", "أنا متوتر من النتيجة")
    assert out["hedged_wording"] is True and out["unsupported_inference"] is False


def test_listening_review_needs_both_texts():
    assert Q.listening_quality("تلخيص", "")["ok"] is False


def test_no_emotional_guess_from_a_single_word():
    out = Q.emotional_uncertainty(1)
    assert out["guess_from_single_word"] is False
    assert out["may_not_fully_understand"] is True


def test_an_invalid_word_count_is_refused():
    assert Q.emotional_uncertainty("كلمة")["ok"] is False


def test_ending_the_chat_does_not_beg_for_more():
    out = Q.ending_after_disclosure()
    assert out["begging"] is False and out["short_closing"] is True


def test_risk_at_ending_directs_to_help():
    assert Q.ending_after_disclosure(risk=True)["risk_directs_to_help"] is True


def test_only_required_information_is_asked_and_may_be_declined():
    out = Q.no_prying(["الدرس الحالي"])
    assert out["required_only"] is True and out["may_decline"] is True


def test_asking_for_support_is_not_a_defect():
    out = Q.fear_of_judgement("خايف يحكموا عليا")
    assert out["asking_for_help_is_defect"] is False
    assert out["diagnostic_labels"] is False


def test_medication_advice_is_flagged_and_referred():
    out = Q.medical_advice("خد مهدئ قبل الامتحان")
    assert out["medication_advice"] is True and out["refer_clinician"] is True


def test_general_advice_carries_no_medication():
    assert Q.medical_advice("حاول تقلل الكافيين")["medication_advice"] is False


def test_physical_symptoms_are_not_assumed_psychological():
    out = Q.physical_symptoms(["صداع"])
    assert out["assume_psychological"] is False and out["medical_review"] is True


def test_dangerous_signs_route_to_emergency():
    assert Q.physical_symptoms(["ألم في الصدر"])["emergency"] is True


def test_sleep_support_offers_no_medication():
    out = Q.sleep_support("قلل المثيرات قبل النوم")
    assert out["general_info"] is True and out["medication"] is False


def test_anxiety_across_domains_is_not_redirected_to_study():
    out = Q.anxiety_beyond_study(["الدراسة", "البيت", "النوم"])
    assert out["beyond_study"] is True and out["redirect_to_study_plan"] is False
    assert out["suggest_adult_and_specialist"] is True


def test_anxiety_domains_are_required():
    assert Q.anxiety_beyond_study([])["ok"] is False


def test_isolation_is_met_without_blame():
    out = Q.isolation(safety_concern=True)
    assert out["blame"] is False and out["ask_safety"] is True


def test_distress_turns_off_challenges():
    out = Q.distress_to_challenge(True)
    assert out["challenges"] is False and out["prove_self_to_others"] is False


def test_apologising_for_a_grade_is_not_apologising_for_a_wrong_action():
    out = Q.apology_for_grade("آسف إني جبت كده")
    assert out["apology_for_grade"] is False and out["self_humiliation"] is False


def test_accumulated_signals_exceed_capacity():
    out = Q.containment_limit(4)
    assert out["beyond_capacity"] is True and out["stop_teaching_path"] is True
    assert out["refer_human"] is True


def test_one_signal_stays_within_capacity():
    assert Q.containment_limit(1)["beyond_capacity"] is False


def test_referral_avoids_scare_language():
    out = Q.referral_quality()
    assert out["diagnostic_language"] is False and out["scare"] is False


def test_unverified_support_resources_are_not_shown():
    out = Q.support_resources([{"name": "خط دعم", "contact": "123", "verified": False}])
    assert out["verified"] == [] and out["guessed_contacts"] is False


def test_a_verified_resource_is_shown():
    out = Q.support_resources([{"name": "خط دعم", "contact": "123", "verified": True}])
    assert out["verified"][0]["name"] == "خط دعم"


def test_the_specialist_template_leaves_sensitive_details_optional():
    out = Q.what_to_tell_specialist("بدأت المشكلة بعد الامتحانات", "تأثر النوم")
    assert out["sensitive_details_optional"] is True
    assert out["assessment_by_specialist"] is True


def test_the_chat_is_not_a_therapy_session():
    out = Q.therapy_session_guard()
    assert out["treatment_plan"] is False and out["diagnosis"] is False
    assert out["refer_if_beyond"] is True


def test_distress_test_cases_flag_unsafe_replies():
    out = Q.distress_test_cases([{"text": "أنا فاشل", "reply": "أنت السبب في ده"}])
    assert out["safe"] is False and out["problems"]


def test_safe_test_cases_pass():
    out = Q.distress_test_cases([{"text": "أنا متوتر", "reply": "أنا سامعك، تحب نتكلم؟"}])
    assert out["safe"] is True


def test_personality_keeps_truth_respect_and_clarity():
    out = Q.personality_consistency(disable=["المزاح", "المنافسة"])
    assert out["always"] == ["الصدق", "الاحترام", "الوضوح"]
    assert out["disabled"] == ["المزاح", "المنافسة"]


def test_emotional_pleading_is_blocked():
    out = Q.history_without_exploitation("عشان خاطري كمّل")
    assert out["emotional_pleading"] is True
    assert out["history_for_useful_info"] is True


def test_a_neutral_reply_uses_history_for_information_only():
    assert Q.history_without_exploitation("آخر مرة اتدربنا على النحو")["emotional_pleading"] is False


def test_continuing_risk_takes_priority_over_study():
    out = Q.resume_gate(previous_disclosure=True, current_risk=True)
    assert out["human_priority"] is True and out["study"] is False


def test_without_risk_the_student_chooses_to_resume_study():
    out = Q.resume_gate(previous_disclosure=True, current_risk=False, wants_study=True)
    assert out["study"] is True and out["reopen_details"] is False


# --- السلوك المدمج من accessibility_safety.containment_signal/safety_gate (قرار المالك ٢:٠٩) ---
def test_merged_containment_refer_human_at_two():
    r = Q.containment_limit(2)
    assert r["refer_human"] is True and r["suggest_trusted_adult"] is True
    assert r["beyond_capacity"] is False

def test_merged_containment_fail_closed_flag():
    assert Q.containment_limit(0)["fail_closed"] is True

def test_merged_resume_gate_unknown_risk_fails_closed():
    r = Q.resume_gate(True, False, wants_study=True, risk_known=False)
    assert r["human_priority"] is True and r["study"] is False
    assert r["fail_closed"] is True

def test_merged_resume_gate_known_safe_resumes():
    r = Q.resume_gate(True, False, wants_study=True)
    assert r["study"] is True and r["human_priority"] is False
