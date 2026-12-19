from kemet_ext import past_papers as P


def test_papers_are_indexed_by_chapter_and_lesson():
    papers = [{"year": 2023, "questions": [
        {"chapter": "العبادات", "lesson": "الوضوء", "text": "اذكر فرائض الوضوء"},
        {"chapter": "العبادات", "lesson": "الصلاة", "text": "ما شروط الصلاة"}]}]
    out = P.index_past_papers(papers)
    assert out["ok"] is True and out["indexed"] == 2
    assert out["by_lesson"]["العبادات / الوضوء"] == 1


def test_an_unplaced_question_is_reported():
    papers = [{"year": 2022, "questions": [{"chapter": "", "lesson": "", "text": "س"}]}]
    out = P.index_past_papers(papers)
    assert out["ok"] is False and len(out["unplaced"]) == 1


def test_asking_for_one_lesson_returns_only_its_questions():
    papers = [{"year": 2023, "questions": [
        {"chapter": "أ", "lesson": "الوضوء", "text": "س١"},
        {"chapter": "أ", "lesson": "الصلاة", "text": "س٢"}]}]
    out = P.index_past_papers(papers, lessons=["الوضوء"])
    assert [q["text"] for q in out["single_lesson"]] == ["س١"]


def test_no_papers_is_a_clear_failure():
    assert P.index_past_papers([])["ok"] is False


def test_the_same_idea_in_two_wordings_is_one_repeated_pattern():
    qs = [{"year": 2019, "text": "اذكر فرائض الوضوء"},
          {"year": 2021, "text": "عدد فرائض الوضوء"}]
    out = P.repeated_patterns(qs)
    assert out["repeated"] and len(out["repeated"][0]["items"]) == 2


def test_unrelated_questions_are_not_merged():
    qs = ["اذكر فرائض الوضوء", "ما حكم بيع الغرر في الفقه"]
    out = P.repeated_patterns(qs)
    assert out["repeated"] == []


def test_repeated_pattern_keeps_the_years():
    qs = [{"year": 2018, "text": "اذكر فرائض الوضوء"},
          {"year": 2020, "text": "عدد فرائض الوضوء"}]
    items = P.repeated_patterns(qs)["repeated"][0]["items"]
    assert {i["year"] for i in items} == {2018, 2020}


def test_a_mock_is_split_by_branch_weights():
    bank = [{"branch": "فقه", "text": "س"} for _ in range(6)] + \
           [{"branch": "نحو", "text": "س"} for _ in range(6)]
    out = P.balanced_mock(bank, [{"name": "فقه", "weight": 2}, {"name": "نحو", "weight": 1}], size=6)
    assert out["ok"] is True
    counts = {}
    for p in out["picks"]:
        counts[p["branch"]] = counts.get(p["branch"], 0) + 1
    assert counts["فقه"] > counts["نحو"]


def test_a_short_bank_reports_the_shortfall():
    out = P.balanced_mock([{"branch": "فقه", "text": "س"}],
                          [{"name": "فقه", "weight": 1}, {"name": "نحو", "weight": 1}], size=6)
    assert out["ok"] is False and {s["branch"] for s in out["shortfall"]} == {"فقه", "نحو"}


def test_no_branches_means_no_mock():
    assert P.balanced_mock([], [])["ok"] is False


def test_a_why_question_is_inferential():
    assert P.question_mode("علل بناء الفعل للمجهول")["mode"] == "استنتاجي"


def test_a_definition_question_is_direct():
    assert P.question_mode("ما تعريف الوضوء")["mode"] == "مباشر"


def test_a_question_with_both_demands_is_compound():
    assert P.question_mode("اذكر شروط الصلاة وعلل اشتراط الطهارة")["mode"] == "مركب"


def test_an_unclear_stem_is_flagged():
    assert P.question_mode("الوضوء")["mode"] == "غير محدد"


def test_weakness_focus_picks_the_lesson_with_most_errors():
    log = [{"lesson": "الوضوء"}, {"lesson": "الوضوء"}, {"lesson": "الصلاة"}]
    bank = [{"lesson": "الوضوء", "text": "س١"}, {"lesson": "الصلاة", "text": "س٢"}]
    out = P.weakness_focus(log, bank)
    assert out["weak"][0]["lesson"] == "الوضوء" and out["questions"][0]["lesson"] == "الوضوء"


def test_no_error_log_means_no_focus_set():
    assert P.weakness_focus([], [])["ok"] is False


def test_a_weak_lesson_without_bank_questions_is_reported():
    out = P.weakness_focus([{"lesson": "الوضوء"}], [{"lesson": "الصلاة", "text": "س"}])
    assert out["ok"] is False


def test_a_full_answer_scores_all_model_marks():
    model = [{"text": "النية", "marks": 2, "keywords": ["النية"]},
             {"text": "الترتيب", "marks": 1, "keywords": ["الترتيب"]}]
    out = P.compare_to_model("النية ثم الترتيب", model)
    assert out["ok"] is True and out["score"] == 3


def test_a_missing_element_is_named():
    model = [{"text": "النية", "marks": 2, "keywords": ["النية"]},
             {"text": "الترتيب", "marks": 1, "keywords": ["الترتيب"]}]
    out = P.compare_to_model("النية فقط", model)
    assert out["ok"] is False and "الترتيب" in out["missing"]


def test_comparison_without_a_model_fails():
    assert P.compare_to_model("أي إجابة", [])["ok"] is False


def test_two_demand_verbs_make_a_compound_question():
    out = P.split_compound("اذكر شروط الوضوء وعلل اشتراط النية")
    assert out["compound"] is True and len(out["demands"]) == 2


def test_a_single_demand_is_not_compound():
    assert P.split_compound("ما حكم قراءة الفاتحة")["compound"] is False


def test_a_compound_question_says_one_line_per_demand():
    out = P.split_compound("عرّف الوضوء واذكر فرائضه")
    assert "سطر مستقل" in out["rule"]


def test_wrong_answers_are_added_to_the_review_bank():
    out = P.add_to_review_bank([{"text": "س١"}, {"text": "س٢"}])
    assert out["added"] == 2 and out["due_in_days"] == 3


def test_the_same_wrong_question_is_not_added_twice():
    first = P.add_to_review_bank([{"text": "س١"}])
    second = P.add_to_review_bank([{"text": "س١"}], existing=first["bank"])
    assert second["added"] == 0 and len(second["bank"]) == 1


def test_review_bank_can_be_empty():
    assert P.add_to_review_bank([])["ok"] is False


def test_an_unfamiliar_question_is_tied_to_a_known_rule():
    out = P.handle_unfamiliar("ما حكم بيع التقسيط مع زيادة السعر",
                              ["بيع التقسيط جائز إذا اتضح الأجل والسعر"])
    assert out["ok"] is True and out["rules"]


def test_an_unfamiliar_question_with_no_matching_rule_is_not_guessed():
    out = P.handle_unfamiliar("سؤال غريب تمامًا", ["الوضوء فرائض وسنن"])
    assert out["ok"] is False and out["rules"] == []


def test_no_stored_rules_blocks_the_guide():
    assert P.handle_unfamiliar("أي سؤال", [])["ok"] is False


def test_accuracy_and_time_per_item_are_computed():
    out = P.accuracy_vs_speed([{"name": "نموذج ١", "items": 10, "correct": 7, "seconds": 600}])
    assert out["sessions"][0]["accuracy"] == 70.0 and out["sessions"][0]["sec_per_item"] == 60.0


def test_over_time_sessions_are_named():
    out = P.accuracy_vs_speed([{"name": "نموذج ٢", "items": 4, "correct": 4,
                               "seconds": 400, "limit_sec_per_item": 60}])
    assert out["over_time"] == ["نموذج ٢"]


def test_no_sessions_is_a_clear_failure():
    assert P.accuracy_vs_speed([])["ok"] is False


def test_deep_questions_are_separated_from_recall():
    bank = ["علل بناء الفعل للمجهول", "ما تعريف الوضوء"]
    out = P.deep_understanding_split(bank)
    assert out["deep"] == ["علل بناء الفعل للمجهول"] and out["recall"] == ["ما تعريف الوضوء"]


def test_a_bank_of_recall_only_is_reported():
    assert P.deep_understanding_split(["ما تعريف الوضوء"])["ok"] is False


def test_pivotal_words_are_explained():
    out = P.pivotal_words("فرّق بين الفرض والسنة")
    assert out["ok"] is True and out["found"][0]["word"] == "فرّق"


def test_a_stem_without_pivotal_words_is_flagged():
    assert P.pivotal_words("الوضوء والصلاة")["ok"] is False


def test_pivotal_word_must_be_a_whole_word():
    # «بيّن» جوّه «تبيين» مش كلمة مفصلية
    assert P.pivotal_words("التبيين في البلاغة")["ok"] is False


def test_error_types_are_counted_and_the_top_cause_is_named():
    out = P.error_breakdown([{"type": "خلط بين متشابهين"},
                             {"type": "خلط بين متشابهين"},
                             {"type": "نسيان معلومة"}])
    assert out["top"] == "خلط بين متشابهين" and out["counts"]["نسيان معلومة"] == 1


def test_an_unknown_error_type_is_kept_aside():
    out = P.error_breakdown([{"type": "حاجة تانية"}])
    assert out["ok"] is False and out["unknown"] == ["حاجة تانية"]


def test_each_top_cause_has_its_own_fix():
    a = P.error_breakdown([{"type": "نسيان معلومة"}])["fix"]
    b = P.error_breakdown([{"type": "خطأ قراءة السؤال"}])["fix"]
    assert a != b


def test_a_condition_in_the_stem_is_extracted():
    out = P.stem_constraints("ما حكم صلاة المسافر إذا نوى الإقامة أربعة أيام")
    assert out["ok"] is True and "إذا" in out["constraints"]


def test_a_stem_without_constraints_says_so():
    assert P.stem_constraints("ما تعريف الوضوء")["ok"] is False
