from kemet_ext import mastery_tracking as M


def test_mastery_map_levels_and_weak_list():
    out = M.mastery_map([{"name": "النحو", "correct": 9, "total": 10},
                         {"name": "البلاغة", "correct": 2, "total": 10},
                         {"name": "الفقه", "total": 0}])
    assert out["ok"] is True
    assert out["weak"] == ["البلاغة"]
    assert out["lessons"][0]["level"] == "متقن"
    assert out["lessons"][2]["level"] == "غير مختبر"


def test_mastery_map_rejects_bad_numbers():
    assert M.mastery_map([{"name": "النحو", "correct": "كتير", "total": 5}])["ok"] is False
    assert M.mastery_map([])["ok"] is False


def test_spacing_by_difficulty_differs():
    assert M.spacing_by_difficulty("النحو", "صعب")["review_in_days"] == [1, 2, 4]
    assert M.spacing_by_difficulty("النحو", "سهل")["review_in_days"] == [3, 7, 14]
    assert M.spacing_by_difficulty("النحو", "مستحيل")["ok"] is False


def test_retrieve_before_summary_blocks_empty_recall():
    out = M.retrieve_before_summary("الطهارة", "", ["شروط"])
    assert out["can_open"] is False


def test_retrieve_before_summary_lists_missing():
    out = M.retrieve_before_summary("الطهارة", "الشروط", ["النية", "التراب"])
    assert out["can_open"] is False and out["missing"] == ["النية", "التراب"]


def test_weakest_detail_finds_lowest():
    out = M.weakest_detail([{"name": "النية", "correct": 4, "total": 5},
                            {"name": "الترتيب", "correct": 1, "total": 5}])
    assert out["weakest"]["detail"] == "الترتيب"


def test_chapter_mastery_reports_weakest():
    out = M.chapter_mastery([{"name": "باب ١", "correct": 9, "total": 10},
                             {"name": "باب ٢", "correct": 3, "total": 10}])
    assert out["weakest"]["chapter"] == "باب ٢" and out["weakest"]["percent"] == 30


def test_repeat_error_alert_fires_after_review():
    assert M.repeat_error_alert("النحو", 2)["alert"] is True
    assert M.repeat_error_alert("النحو", 0)["alert"] is False
    assert M.repeat_error_alert("", 1)["ok"] is False


def test_long_gap_retrieval_needs_real_gap():
    assert M.long_gap_retrieval(3, True)["enough_gap"] is False
    out = M.long_gap_retrieval(20, False)
    assert out["enough_gap"] is True and out["ready"] is False


def test_never_tested_lists_unattempted():
    out = M.never_tested([{"name": "النحو", "attempts": 2}, "البلاغة"])
    assert out["untested"] == ["البلاغة"]


def test_reprioritise_limits_order_near_deadline():
    out = M.reprioritise_near_deadline([{"name": "أ", "weight": 1},
                                        {"name": "ب", "weight": 5},
                                        {"name": "ج", "weight": 3}], 4)
    assert out["order"][0]["lesson"] == "ب" and len(out["order"]) == 3


def test_recall_effort_flags_hard_correct_answer():
    out = M.recall_effort(True, "شاق")
    assert out["shaky"] is True
    assert M.recall_effort(True, "غريب")["ok"] is False


def test_classify_error_cause_maps_fix():
    assert M.classify_error_cause("خلط")["fix"].startswith("جدول")
    assert M.classify_error_cause("مزاج")["ok"] is False


def test_pre_question_warning_matches_similar_error():
    out = M.pre_question_warning("حكم التيمم عند فقد الماء",
                                 [{"rule": "التيمم عند فقد الماء"}])
    assert out["warnings"] and "شبيه" in out["verdict"]


def test_merge_similar_errors_groups_by_rule():
    out = M.merge_similar_errors([{"rule": "النية", "error": "نسيت النية"},
                                  {"rule": "النية", "error": "النية مش شرط"}])
    assert len(out["files"]) == 1 and len(out["files"][0]["errors"]) == 2


def test_fix_before_solution_gates_solution():
    assert M.fix_before_solution("")["show_solution"] is False
    assert M.fix_before_solution("حاولت")["show_solution"] is True


def test_error_age_flags_chronic():
    out = M.error_age([{"error": "الخلط", "since": "2026-11-01"}], "2026-12-14")
    assert out["chronic"] == ["الخلط"]
    assert M.error_age([], "2026-12-14")["ok"] is False
    assert M.error_age([{"error": "x", "since": "2026-11-01"}], "14/12")["ok"] is False


def test_close_error_needs_three_in_a_row():
    assert M.close_error([True, True, False, True])["closed"] is False
    assert M.close_error([True, True, True])["closed"] is True
    assert M.close_error([])["ok"] is False


def test_new_question_same_idea_rejects_identical():
    assert M.new_question_same_idea("حكم التيمم", "حكم التيمم")["ok"] is False
    assert M.new_question_same_idea("حكم التيمم", "شروط التيمم")["ok"] is True


def test_slip_vs_ignorance_splits_causes():
    assert M.slip_vs_ignorance("سهو")["kind"] == "سهو"
    assert M.slip_vs_ignorance("نسيان")["kind"] == "جهل"
    assert M.slip_vs_ignorance("طقس")["ok"] is False


def test_repeat_threshold_alerts_at_limit():
    assert M.repeat_threshold(3, 3)["alert"] is True
    assert M.repeat_threshold(1, 3)["alert"] is False
    assert M.repeat_threshold(3, 0)["ok"] is False


def test_linked_errors_keeps_chain():
    out = M.linked_errors(["خطوة ١", "خطوة ٢"])
    assert out["chain"] == ["خطوة ١", "خطوة ٢"]
    assert "أول خطأ" in out["rule"]


def test_review_errors_before_test_blocks_new_test():
    out = M.review_errors_before_test("النحو", [{"error": "الخلط"}])
    assert out["blocked"] is True
    assert M.review_errors_before_test("النحو", [])["blocked"] is False


def test_quick_round_caps_size():
    out = M.quick_round(["أ", "ب", "ج", "د", "هـ", "و"], 5)
    assert out["size"] == 5
    assert M.quick_round([], 5)["ok"] is False


def test_madhhab_confusion_asks_for_madhhab():
    assert M.madhhab_confusion("الخلط")["needs_madhhab"] is True
    assert M.madhhab_confusion("الخلط", "الشافعي")["needs_madhhab"] is False


def test_distinguish_two_rulings_needs_two_points():
    assert M.distinguish_two_rulings("الفرض", "الواجب", ["الحكم"])["ok"] is False
    assert M.distinguish_two_rulings("الفرض", "الواجب", ["الحكم", "الإثم"])["ok"] is True


def test_group_errors_by_lesson_builds_drills():
    out = M.group_errors_by_lesson([{"lesson": "النحو", "error": "الخلط"},
                                    {"lesson": "النحو", "error": "الإعراب"}])
    assert out["groups"][0]["lesson"] == "النحو" and "تمرين" in out["groups"][0]["drill"]
