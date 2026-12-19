from kemet_ext import question_forms as Q


def test_a_missing_pillar_blocks_the_qiyas_question():
    out = Q.qiyas_pillars({"أصل": "أ", "فرع": "ب"})
    assert out["ok"] is False and "حكم" in out["missing"]


def test_a_pillar_without_a_source_is_refused():
    out = Q.qiyas_pillars({"أصل": "أ", "فرع": "ب", "حكم": "ج", "علة": "د",
                           "مصدر_أصل": "١", "مصدر_فرع": "٢", "مصدر_حكم": "٣"})
    assert out["ok"] is False and out["unsourced"] == ["علة"]


def test_a_full_qiyas_record_passes():
    out = Q.qiyas_pillars({"أصل": "أ", "فرع": "ب", "حكم": "ج", "علة": "د",
                           "مصدر_أصل": "١", "مصدر_فرع": "٢", "مصدر_حكم": "٣", "مصدر_علة": "٤"})
    assert out["ok"] is True


def test_an_unspecified_hadith_demand_is_refused():
    assert Q.hadith_demands({}, {})["ok"] is False


def test_an_answer_without_references_is_refused():
    assert Q.hadith_demands({"demand": "عزو"}, {"references": []})["ok"] is False


def test_a_reference_without_a_source_is_refused():
    out = Q.hadith_demands({"demand": "إسناد"}, {"references": [{"source": ""}]})
    assert out["ok"] is False


def test_a_well_referenced_hadith_answer_passes():
    out = Q.hadith_demands({"demand": "عزو"}, {"references": [{"source": "صحيح البخاري"}]})
    assert out["ok"] is True


def test_a_citation_link_missing_the_rule_is_refused():
    out = Q.citation_question({"witness": "بيت", "evidence_part": "موضع"})
    assert out["ok"] is False and "rule" in out["missing"]


def test_a_stem_that_reveals_the_witness_is_refused():
    out = Q.citation_question({"witness": "وما نيل المطالب بالتمني",
                               "evidence_part": "التمني", "rule": "الاستدلال",
                               "stem": "وما نيل المطالب بالتمني"})
    assert out["ok"] is False and out["reveals_answer"] is True


def test_a_clean_citation_question_passes():
    out = Q.citation_question({"witness": "وما نيل المطالب بالتمني",
                               "evidence_part": "التمني", "rule": "الاستدلال"})
    assert out["ok"] is True


def test_a_madhhab_difference_without_conditions_is_refused():
    out = Q.madhhab_difference({"issue": "القبض", "differences": [{"text": "سنة"}]})
    assert out["ok"] is False


def test_a_madhhab_difference_generates_one_point_question():
    out = Q.madhhab_difference({"issue": "القبض",
                                "differences": [{"text": "سنة", "condition": "في الفرض",
                                                 "source": "المغني"}]})
    assert out["ok"] is True and "القبض" in out["stem"]


def test_an_untyped_problem_is_refused():
    assert Q.problem_matrix([{"id": "p1"}])["ok"] is False


def test_a_missing_problem_type_is_reported():
    out = Q.problem_matrix([{"id": "p1", "type": "تعويض"}, {"id": "p2", "type": "مقارنة"}])
    assert out["ok"] is False and "رسم" in out["missing"]


def test_all_six_problem_types_pass():
    items = [{"id": str(i), "type": t} for i, t in enumerate(Q.PROBLEM_TYPES)]
    assert Q.problem_matrix(items)["ok"] is True


def test_a_law_without_a_condition_is_refused():
    out = Q.law_selection({"laws": [{"id": "l1"}], "answer_law": "l1"})
    assert out["ok"] is False


def test_an_answer_law_outside_the_list_is_refused():
    out = Q.law_selection({"laws": [{"id": "l1", "condition": "سرعة ثابتة"}], "answer_law": "l2"})
    assert out["ok"] is False


def test_a_law_selection_question_passes():
    out = Q.law_selection({"laws": [{"id": "l1", "condition": "سرعة ثابتة"}], "answer_law": "l1"})
    assert out["ok"] is True and "شرط" in out["stem"]


def test_a_ragged_table_is_refused():
    out = Q.table_question({"columns": ["أ", "ب"], "rows": [["1"]]}, {"column": "أ", "value": "1"})
    assert out["ok"] is False


def test_a_claim_unsupported_by_the_table_is_refused():
    out = Q.table_question({"columns": ["أ"], "rows": [["1"]]}, {"column": "أ", "value": "9"})
    assert out["ok"] is False


def test_a_supported_table_claim_passes():
    out = Q.table_question({"columns": ["أ"], "rows": [["1"], ["2"]]},
                           {"column": "أ", "value": "2"})
    assert out["ok"] is True and out["rows"] == 2


def test_two_changed_variables_are_refused():
    out = Q.condition_change({"changed": ["أ", "ب"], "rule": "ق", "verifiable": True,
                              "source": "م"})
    assert out["ok"] is False


def test_an_unverifiable_outcome_is_refused():
    out = Q.condition_change({"changed": ["أ"], "rule": "ق", "verifiable": False, "source": "م"})
    assert out["ok"] is False


def test_a_single_verified_change_passes():
    out = Q.condition_change({"changed": ["الحرارة"], "rule": "قانون الغاز", "verifiable": True,
                              "source": "الكتاب ص ٤٠"})
    assert out["ok"] is True and "الحرارة" in out["stem"]


def test_near_identical_stems_are_flagged_as_clones():
    a = {"id": "q1", "stem": "ما حكم المسح على الخفين في السفر الطويل"}
    b = {"id": "q2", "stem": "ما حكم المسح على الخفين في السفر الطويل"}
    out = Q.semantic_clone(a, b)
    assert out["ok"] is False and out["needs_decision"] is True


def test_different_stems_are_not_clones():
    a = {"id": "q1", "stem": "ما شروط صحة الوضوء"}
    b = {"id": "q2", "stem": "اذكر أركان الصلاة الخمسة"}
    assert Q.semantic_clone(a, b)["ok"] is True


def test_a_swapped_question_pair_is_flagged():
    a = {"id": "q1", "stem": "ما عاصمة مصر", "answer": "القاهرة"}
    b = {"id": "q2", "stem": "ما عاصمة مصر", "answer": "القاهرة"}
    assert Q.reversed_question(a, b)["ok"] is True


def test_an_incomplete_operation_fingerprint_is_refused():
    assert Q.operation_fingerprint({"concept": "أ"})["ok"] is False


def test_the_fingerprint_joins_concept_verb_and_output():
    out = Q.operation_fingerprint({"concept": "الوضوء", "verb": "اذكر", "output_kind": "قائمة"})
    assert out["fingerprint"] == "الوضوء|اذكر|قائمة"


def test_questions_sharing_an_operation_are_grouped():
    items = [{"id": "q1", "concept": "أ", "verb": "اذكر", "output_kind": "قائمة"},
             {"id": "q2", "concept": "أ", "verb": "اذكر", "output_kind": "قائمة"},
             {"id": "q3", "concept": "ب", "verb": "علل", "output_kind": "سبب"}]
    out = Q.group_by_operation(items)
    assert len(out["repeated"]) == 1


def test_an_operation_group_with_a_bad_question_is_refused():
    out = Q.group_by_operation([{"id": "q1", "concept": "أ"}])
    assert out["ok"] is False


def test_different_answers_on_the_same_paragraph_are_flagged():
    items = [{"id": "q1", "concept": "أ", "paragraph_id": "p1", "answer": "جائز"},
             {"id": "q2", "concept": "أ", "paragraph_id": "p1", "answer": "ممنوع"}]
    out = Q.hidden_answer_diff(items)
    assert out["ok"] is False and out["review"] is True


def test_identical_answers_pass():
    items = [{"id": "q1", "concept": "أ", "paragraph_id": "p1", "answer": "جائز"},
             {"id": "q2", "concept": "أ", "paragraph_id": "p1", "answer": "جائز"}]
    assert Q.hidden_answer_diff(items)["ok"] is True


def test_repeated_questions_lower_the_true_diversity():
    items = [{"id": str(i), "concept": "أ", "demand": "اذكر", "response_mode": "لفظ"}
             for i in range(6)]
    out = Q.true_diversity(items)
    assert out["ok"] is False and out["distinct"] == 1


def test_diverse_questions_pass():
    items = [{"id": str(i), "concept": f"م{i}", "demand": "اذكر", "response_mode": "لفظ"}
             for i in range(5)]
    assert Q.true_diversity(items)["ok"] is True


def test_an_empty_set_has_no_diversity():
    assert Q.true_diversity([])["ok"] is False


def test_a_word_level_difference_needs_a_decision():
    out = Q.word_diff_review("يجب الوضوء عند القيام", "يجب الوضوء عند النوم")
    assert out["ok"] is False and out["needs_decision"] is True


def test_identical_text_has_no_difference():
    assert Q.word_diff_review("نص واحد", "نص واحد")["ok"] is True
