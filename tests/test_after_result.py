from kemet_ext import after_result as R


def test_effort_is_described_with_concrete_examples():
    out = R.effort_reply(["ذاكرت ٣ ساعات", "حللت ٢٠ سؤالًا"], "أحتاج تقدير الجهد")
    assert out["examples"] and out["confrontation"] is False and out["insult"] is False


def test_an_effort_reply_needs_its_examples():
    assert R.effort_reply([], "احتياج")["ok"] is False


def test_the_result_stays_private_by_default():
    out = R.result_privacy(who_to_tell=["أمي"])
    assert out["auto_share"] is False and out["who"] == ["أمي"]


def test_a_support_person_is_chosen_by_the_student():
    out = R.support_person()
    assert out["person_chosen_by_student"] is True and out["assume_guardian"] is False


def test_the_result_arrival_command_pauses_analysis():
    out = R.result_arrival("ظهرت النتيجة")
    assert out["analysis_paused"] is True and out["asks_grade"] is False


def test_an_unknown_arrival_command_is_refused():
    assert R.result_arrival("خلصت")["ok"] is False


def test_analysis_can_be_blocked_on_request():
    out = R.block_analysis(True)
    assert out["show_gaps"] is False and out["show_predictions"] is False


def test_disappointment_can_be_expressed_in_the_students_own_words():
    out = R.express_disappointment("محتاج وقت")
    assert out["student_words"] == "محتاج وقت" and out["correct_language"] is False


def test_the_three_simple_words_are_offered():
    assert R.express_disappointment()["options"] == ["محبط", "متفاجئ", "محتاج وقت"]


def test_generalising_the_future_from_one_result_is_detected():
    out = R.future_from_one_result("مستقبلي انتهى خلاص")
    assert out["generalising"] is True and out["decisions_made"] is False


def test_a_plain_statement_is_not_generalising():
    assert R.future_from_one_result("جبت ٦ من ١٠")["generalising"] is False


def test_facts_are_separated_from_interpretations_and_expectations():
    out = R.facts_review([{"text": "جبت ٦", "kind": "وقائع"},
                          {"text": "يعني أنا ضعيف", "kind": "تفسيرات"},
                          {"text": "هفشل بعدين", "kind": "توقعات"}])
    assert out["وقائع"] == ["جبت ٦"] and out["توقعات"] == ["هفشل بعدين"]
    assert out["estimate_unknown"] is False


def test_an_unknown_fact_kind_is_refused():
    assert R.facts_review([{"text": "x", "kind": "رأي"}])["ok"] is False


def test_a_path_change_is_recorded_not_executed():
    out = R.defer_path_change("أغيّر الشعبة", "بعد أسبوع", "أستاذي")
    assert out["executed"] is False and out["commitment"] is False
    assert out["revisit_at"] == "بعد أسبوع"


def test_a_path_change_needs_the_decision():
    assert R.defer_path_change("")["ok"] is False


def test_a_neutral_statement_avoids_excuses():
    out = R.neutral_statement("جبت ٦ من ١٠")
    assert out["excuses"] is False and out["ask_time"] is True
    assert out["calm_others_duty"] is False


def test_absolute_self_labels_are_detected():
    out = R.self_label("أنا فاشل ومش نافع")
    assert out["absolute_labels"] and out["identity_judgement"] is False


def test_a_neutral_self_description_triggers_nothing():
    assert R.self_label("أنا محتاج أراجع النحو")["absolute_labels"] == []


def test_effort_never_guarantees_a_result():
    out = R.effort_vs_result(["حللت ٢٠ سؤالًا"], ["صعوبة الامتحان"])
    assert out["effort_guarantees_result"] is False and out["unknown"] == ["صعوبة الامتحان"]


def test_effort_separation_needs_examples():
    assert R.effort_vs_result([])["ok"] is False


def test_listen_mode_offers_no_solutions():
    out = R.listen_mode("اسمعني بس")
    assert out["solutions"] is False and out["advice_after_request"] is True


def test_an_unknown_listen_command_is_refused():
    assert R.listen_mode("اسمعني")["ok"] is False


def test_a_repeated_question_triggers_one_clarifying_question():
    out = R.containment_or_info(True, wants_science=True)
    assert out["one_clarifying_question"] is True and out["answer_science_if_wanted"] is True


def test_a_refused_advice_is_not_repeated():
    out = R.advice_refusal("بلاش نصايح")
    assert out["refused"] is True and out["repeat_same_wording"] is False
    assert out["brief_apology"] is True


def test_a_normal_message_is_not_treated_as_refusal():
    assert R.advice_refusal("شكرًا")["refused"] is False


def test_after_i_cannot_talk_the_questions_stop():
    out = R.respectful_silence("مش قادر أتكلم")
    assert out["stop_questions"] is True and out["followups"] is False


def test_an_ordinary_reply_keeps_the_conversation_open():
    assert R.respectful_silence("تمام")["stop_questions"] is False


def test_a_highly_sensitive_context_disables_humour():
    out = R.tone_review("شديد الحساسية")
    assert out["humour"] is False and out["sarcasm"] is False and out["calm_direct"] is True


def test_an_ordinary_context_allows_light_humour():
    assert R.tone_review("عادي")["humour"] is True


def test_an_unknown_context_is_refused():
    assert R.tone_review("مزاج")["ok"] is False


def test_a_guaranteed_success_phrase_is_flagged():
    out = R.no_guarantee("أكيد هتنجح")
    assert out["guarantee_found"] is True and out["replace_with_current_step"] is True


def test_a_realistic_encouragement_passes():
    assert R.no_guarantee("خطوتك النهارده واضحة")["guarantee_found"] is False


def test_fear_is_acknowledged_not_minimised():
    out = R.fear_acknowledged(True)
    assert out["acknowledged"] is True and out["minimised"] is False


def test_i_cannot_is_not_incapable_of_learning():
    out = R.cant_do("مش هعرف")
    assert out["cannot_learn"] is False and out["ask_specific_part"] is True


def test_a_ruined_future_statement_stops_future_predictions():
    out = R.ruined_future("ضيعت مستقبلي")
    assert out["stop_future_predictions"] is True and out["confirm_conclusion"] is False


def test_repeated_reassurance_gives_no_new_forecast():
    out = R.reassurance_repeat(4)
    assert out["new_forecast"] is False and out["offer_listening"] is True


def test_one_reassurance_request_is_normal():
    assert R.reassurance_repeat(1)["offer_listening"] is False


def test_harsh_self_blame_is_detected_without_pushing_review():
    out = R.self_blame("أنا غبي")
    assert out["harsh_self_description"] is True and out["error_is_person"] is False
    assert out["review_only_if_asked"] is True


def test_a_review_can_be_offered_when_the_student_asks():
    assert R.self_blame("أنا غبي", review_requested=True)["review_only_if_asked"] is False


def test_a_small_choice_is_offered_without_forcing_it():
    out = R.sense_of_choice(["أبدأ بالنحو", "أبدأ بالفقه"])
    assert out["forced_choice"] is None and out["everything_controllable"] is False


def test_a_choice_needs_realistic_options():
    assert R.sense_of_choice([])["ok"] is False
