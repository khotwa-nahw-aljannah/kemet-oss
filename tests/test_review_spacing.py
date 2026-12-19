from kemet_ext import review_spacing as S


def test_each_subject_has_its_own_factor():
    out = S.subject_factor("فقه", [90, 85])
    assert out["updated"] is True and out["affects_other_materials"] is False


def test_a_strong_result_lengthens_the_interval():
    assert S.subject_factor("فقه", [90], 1.0)["factor"] > 1.0


def test_a_weak_result_shortens_the_interval():
    assert S.subject_factor("فقه", [40], 1.0)["factor"] < 1.0


def test_a_material_needs_its_name():
    assert S.subject_factor("", [80])["ok"] is False


def test_an_out_of_range_result_is_refused():
    assert S.subject_factor("فقه", [140])["ok"] is False


def test_a_school_period_pushes_the_review_later():
    out = S.busy_periods([{"start": "08:00", "end": "14:00"}], "09:30")
    assert out["moved"] is True and out["time"] == "14:00"


def test_a_free_time_is_allowed():
    out = S.busy_periods([{"start": "08:00", "end": "14:00"}], "16:00")
    assert out["allowed"] is True and out["moved"] is False


def test_an_invalid_busy_period_is_refused():
    assert S.busy_periods([{"start": "14:00", "end": "08:00"}], "09:00")["ok"] is False


def test_verbatim_text_has_its_own_interval():
    out = S.item_kind("نص حرفي")
    assert out["verbatim"] is True and out["base_days"] < S.item_kind("معنى")["base_days"]


def test_an_unknown_item_kind_is_refused():
    assert S.item_kind("قصة")["ok"] is False


def test_definition_keys_are_scored_separately():
    out = S.definition_keys("الوضوء استعمال ماء طهور في أعضاء مخصوصة",
                            ["ماء طهور", "أعضاء مخصوصة"])
    assert out["separate_scoring"] is True and len(out["keys"]) == 2


def test_a_key_missing_from_the_definition_is_refused():
    out = S.definition_keys("الوضوء استعمال ماء", ["نية"])
    assert out["ok"] is False and out["missing"] == ["نية"]


def test_a_rule_and_its_condition_are_one_unit():
    out = S.conditional_rule("البيع جائز", "إذا خلا من الغرر", "بيع الغرر")
    assert out["unit"]["exception"] == "بيع الغرر" and out["test_condition_separately"] is True


def test_a_conditional_rule_needs_its_condition():
    assert S.conditional_rule("قاعدة", "")["ok"] is False


def test_a_shahid_has_two_results():
    out = S.evidence_link("وما نيل المطالب بالتمني", "الاستدلال على أن التمني لا يكفي")
    assert len(out["two_results"]) == 2


def test_a_shahid_needs_its_wajh():
    assert S.evidence_link("شاهد", "")["ok"] is False


def test_a_law_card_is_split_into_parts():
    out = S.law_card("ج = ت × م", "ج: جهد", "فولت", "ثبات الحرارة")
    assert out["independent_dates"] is True and set(out["parts"]) == set(S.LAW_PARTS)


def test_an_incomplete_law_card_is_refused():
    out = S.law_card("ج = ت × م", "جهد", "", "ثبات")
    assert out["ok"] is False and out["missing"] == ["الوحدات"]


def test_a_correct_stage_order_passes():
    out = S.stages_order(["أ", "ب", "ج"], ["أ", "ب", "ج"])
    assert out["order_correct"] is True and out["wrong_positions"] == []


def test_a_wrong_stage_order_is_located():
    out = S.stages_order(["أ", "ب", "ج"], ["ب", "أ", "ج"])
    assert out["order_correct"] is False and out["wrong_positions"] == [1, 2]


def test_stage_order_needs_two_stages():
    assert S.stages_order(["أ"], ["أ"])["ok"] is False


def test_the_weakest_part_sets_the_next_review():
    out = S.multi_part_concept(["أ", "ب", "ج"], ["أ", "ج"])
    assert out["schedule_from"] == "ب" and out["weakest_first"] is True


def test_a_concept_needs_its_required_parts():
    assert S.multi_part_concept([], ["أ"])["ok"] is False


def test_opening_a_lesson_is_not_a_review():
    out = S.reading_is_not_review("فتح الدرس")
    assert out["counts_as_review"] is False and out["starts_schedule"] is False


def test_retrieval_starts_the_schedule():
    out = S.reading_is_not_review("استرجاع")
    assert out["counts_as_review"] is True and out["starts_schedule"] is True


def test_an_unknown_activity_is_refused():
    assert S.reading_is_not_review("سماع")["ok"] is False


def test_only_the_missing_part_is_rescheduled():
    out = S.partial_retrieval("الحكم: ركن", ["الحكم", "الدليل"])
    assert out["reschedule"] == ["الدليل"] and out["repeat_whole_lesson"] is False


def test_a_partial_retrieval_needs_required_parts():
    assert S.partial_retrieval("إجابة", [])["ok"] is False


def test_a_lucky_guess_gets_no_long_interval():
    out = S.guess_penalty(True, 0.3)
    assert out["long_interval"] is False and out["guess"] is True


def test_a_confident_correct_answer_earns_a_long_interval():
    out = S.guess_penalty(True, 0.9)
    assert out["long_interval"] is True and out["guess"] is False


def test_an_invalid_confidence_is_refused():
    assert S.guess_penalty(True, 2)["ok"] is False
