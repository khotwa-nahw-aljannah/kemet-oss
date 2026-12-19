from kemet_ext import item_stats as S


def test_a_small_sample_has_no_difficulty_class():
    assert S.difficulty_rate(20, 20)["ok"] is False


def test_a_sufficient_sample_reports_rate_level_and_date():
    out = S.difficulty_rate(90, 100, "2026-12-01")
    assert out["ok"] is True and out["level"] == "سهل" and out["measured_at"] == "2026-12-01"


def test_a_low_rate_is_hard():
    assert S.difficulty_rate(10, 100)["level"] == "صعب"


def test_impossible_counts_are_refused():
    assert S.difficulty_rate(120, 100)["ok"] is False


def test_a_weak_discrimination_index_is_flagged():
    out = S.discrimination(18, 30, 15, 30)
    assert out["ok"] is False and out["weak"] is True


def test_a_strong_discrimination_index_passes():
    assert S.discrimination(27, 30, 6, 30)["ok"] is True


def test_an_empty_group_has_no_discrimination():
    assert S.discrimination(0, 0, 5, 30)["ok"] is False


def test_a_distractor_beating_the_key_is_flagged():
    out = S.distractor_analysis({"أ": 40, "ب": 10}, "ب")
    assert out["ok"] is False and out["review"] is True


def test_a_key_beating_all_distractors_passes():
    assert S.distractor_analysis({"أ": 10, "ب": 40}, "ب")["ok"] is True


def test_a_missing_key_is_refused():
    assert S.distractor_analysis({"أ": 10}, "ج")["ok"] is False


def test_an_exceptional_failure_pauses_the_question():
    out = S.global_failure(0.8, 0.3)
    assert out["ok"] is False and out["paused"] is True


def test_an_ordinary_failure_passes():
    assert S.global_failure(0.35, 0.3)["ok"] is True


def test_a_zero_cohort_average_cannot_be_compared():
    assert S.global_failure(0.5, 0)["ok"] is False


def test_a_drift_from_the_editor_target_is_reported():
    out = S.difficulty_spread({"سهل": 90, "صعب": 10}, {"سهل": 0.5, "صعب": 0.5})
    assert out["ok"] is False and "سهل" in out["drift"]


def test_matching_the_target_passes():
    assert S.difficulty_spread({"سهل": 50, "صعب": 50}, {"سهل": 0.5, "صعب": 0.5})["ok"] is True


def test_no_target_proportions_means_no_check():
    assert S.difficulty_spread({"سهل": 5}, {})["ok"] is False


def test_a_confusion_between_two_concepts_is_detected():
    out = S.confusion_index({"concepts": ["أ", "ب"], "rate": 0.4}, {"أ": 0.8, "ب": 0.7})
    assert out["ok"] is False and "خلط" in out["verdict"]


def test_a_pair_item_without_two_concepts_is_refused():
    assert S.confusion_index({"concepts": ["أ"]}, {"أ": 0.5})["ok"] is False


def test_a_pair_item_in_line_with_single_items_passes():
    assert S.confusion_index({"concepts": ["أ", "ب"], "rate": 0.75},
                             {"أ": 0.8, "ب": 0.7})["ok"] is True


def test_a_thin_category_blocks_its_threshold():
    out = S.category_thresholds({"فقه": {"attempts": 100, "correct": 60},
                                 "نحو": {"attempts": 5, "correct": 3}})
    assert out["ok"] is False and "نحو" in out["thin"]


def test_thresholds_are_computed_per_category():
    out = S.category_thresholds({"فقه": {"attempts": 100, "correct": 60},
                                 "نحو": {"attempts": 100, "correct": 30}})
    assert out["ok"] is True and out["thresholds"]["فقه"] != out["thresholds"]["نحو"]


def test_a_small_sample_interval_is_not_final():
    out = S.confidence_interval(15, 20)
    assert out["ok"] is False and out["final"] is False


def test_a_large_sample_interval_is_final():
    out = S.confidence_interval(70, 100)
    assert out["ok"] is True and out["low"] < out["rate"] < out["high"]


def test_the_interval_stays_inside_zero_and_one():
    out = S.confidence_interval(0, 40)
    assert out["low"] >= 0 and out["high"] <= 1


def test_zero_attempts_have_no_interval():
    assert S.confidence_interval(0, 0)["ok"] is False


def test_a_chapter_missing_a_cognitive_operation_is_reported():
    out = S.cognitive_balance([{"id": "q1", "cognitive": "استرجاع"},
                               {"id": "q2", "cognitive": "تطبيق"}])
    assert out["ok"] is False and "تركيب" in out["missing"]


def test_an_item_without_a_cognitive_tag_is_refused():
    assert S.cognitive_balance([{"id": "q1"}])["ok"] is False


def test_a_balanced_chapter_passes():
    items = [{"id": str(i), "cognitive": k} for i, k in enumerate(S.COGNITIVE)]
    assert S.cognitive_balance(items)["ok"] is True


def test_ambiguity_complaints_pause_the_hard_label():
    out = S.ambiguity_check([{"text": "السؤال مش واضح"}, {"text": "جميل"}])
    assert out["ok"] is False and out["paused"] is True


def test_no_ambiguity_complaints_passes():
    assert S.ambiguity_check([{"text": "كان صعب"}])["ok"] is True


def test_every_irab_face_needs_a_condition():
    out = S.irab_faces("زيد", [{"condition": "فاعل"}, {"condition": ""}])
    assert out["ok"] is False and out["missing"] == [2]


def test_faces_with_conditions_pass():
    assert S.irab_faces("زيد", [{"condition": "مبتدأ"}])["ok"] is True


def test_an_answer_without_a_preferring_context_is_refused():
    assert S.irab_answer([{"condition": "فاعل"}], "")["ok"] is False


def test_an_answer_rejecting_an_approved_face_is_refused():
    out = S.irab_answer([{"condition": "فاعل", "rejected": True}], "فاعل")
    assert out["ok"] is False


def test_an_answer_that_accepts_all_faces_passes():
    out = S.irab_answer([{"condition": "مبتدأ"}, {"condition": "خبر"}], "مبتدأ")
    assert out["ok"] is True and out["preferred"] == 1


def test_a_missing_verse_is_refused():
    assert S.irab_context("", "زيد", [])["ok"] is False


def test_a_contextual_word_without_a_position_is_refused():
    out = S.irab_context("إن زيدًا قائم", "زيدًا", [{"word": "إن"}])
    assert out["ok"] is False


def test_a_full_context_passes():
    out = S.irab_context("إن زيدًا قائم", "زيدًا", [{"word": "إن", "position": 1}])
    assert out["ok"] is True


def test_irab_grading_needs_the_function_operator_and_mark():
    out = S.irab_grading([{"part": "الوظيفة", "points": 1}])
    assert out["ok"] is False and "العامل" in out["missing"]


def test_irab_grading_sums_the_points():
    out = S.irab_grading([{"part": "الوظيفة", "points": 1}, {"part": "العامل", "points": 1},
                          {"part": "العلامة", "points": 0.5}])
    assert out["ok"] is True and out["total"] == 2.5


def test_a_part_without_points_is_refused():
    out = S.irab_grading([{"part": "الوظيفة"}, {"part": "العامل", "points": 1},
                          {"part": "العلامة", "points": 1}])
    assert out["ok"] is False


def test_an_incomplete_chain_is_refused():
    assert S.takhreej_chain({"أصل": "أ"})["ok"] is False


def test_an_unreferenced_link_is_refused():
    out = S.takhreej_chain({"أصل": "أ", "فرع": "ب", "جامع": "ج", "حكم": "د",
                            "مرجع_أصل": "١", "مرجع_فرع": "٢", "مرجع_جامع": "٣"})
    assert out["ok"] is False and out["unreferenced"] == ["حكم"]


def test_a_documented_chain_passes():
    record = {"أصل": "أ", "فرع": "ب", "جامع": "ج", "حكم": "د",
              "مرجع_أصل": "١", "مرجع_فرع": "٢", "مرجع_جامع": "٣", "مرجع_حكم": "٤"}
    assert S.takhreej_chain(record)["ok"] is True


def test_a_question_is_generated_for_one_link():
    record = {"أصل": "البر", "فرع": "البيع", "جامع": "المعاوضة", "حكم": "الجواز",
              "مرجع_أصل": "١", "مرجع_فرع": "٢", "مرجع_جامع": "٣", "مرجع_حكم": "٤"}
    out = S.takhreej_question(record, "جامع")
    assert out["ok"] is True and "المعاوضة" in out["answer"]


def test_an_unknown_link_is_refused():
    record = {"أصل": "أ", "فرع": "ب", "جامع": "ج", "حكم": "د",
              "مرجع_أصل": "١", "مرجع_فرع": "٢", "مرجع_جامع": "٣", "مرجع_حكم": "٤"}
    assert S.takhreej_question(record, "علة")["ok"] is False


def test_an_incomplete_chain_blocks_the_question():
    assert S.takhreej_question({"أصل": "أ"}, "أصل")["blocked"] is True
