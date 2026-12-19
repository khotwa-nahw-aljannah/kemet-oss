from kemet_ext import azhari_subjects as A


def test_the_curriculum_term_passes():
    assert A.term_consistency("الاستحاضة", ["الاستحاضة"])["ok"] is True


def test_an_unapproved_synonym_is_flagged():
    out = A.term_consistency("الحدث الأصغر", ["الاستحاضة"])
    assert out["ok"] is False and "المقرر" in out["verdict"]


def test_an_empty_term_is_refused():
    assert A.term_consistency("", ["أ"])["ok"] is False


def test_a_compound_question_is_split_and_checked():
    out = A.two_part_question({"first": "عرّف", "second": "مثّل",
                               "answer": {"answer_first": "أ", "answer_second": "ب"}})
    assert out["ok"] is True and out["parts"] == 2


def test_a_missing_second_part_is_reported():
    out = A.two_part_question({"first": "عرّف", "second": "مثّل", "answer": {"answer_first": "أ"}})
    assert out["ok"] is False and out["missing"] == ["الثاني"]


def test_a_single_part_question_is_not_compound():
    assert A.two_part_question({"first": "عرّف"})["ok"] is False


def test_the_round_is_ordered_by_difficulty():
    out = A.timed_round([{"id": "s", "difficulty": 3}, {"id": "e", "difficulty": 1}], 30)
    assert out["order"][0] == "e" and out["seconds"] == 60


def test_a_deferred_question_is_marked():
    out = A.timed_round([{"id": "a", "difficulty": 2, "stuck": True},
                         {"id": "b", "difficulty": 1}], 30)
    assert out["deferred"] == ["a"]


def test_an_invalid_time_is_refused():
    assert A.timed_round([{"id": "a"}], 0)["ok"] is False


def test_true_false_needs_a_reason():
    assert A.true_false_answer({"verdict": "خطأ"})["ok"] is False


def test_true_false_with_a_short_correction_passes():
    out = A.true_false_answer({"verdict": "خطأ", "correction": "الصواب أنه سنة"})
    assert out["ok"] is True


def test_an_unspecified_verdict_is_refused():
    assert A.true_false_answer({"verdict": "؟", "reason": "س"})["ok"] is False


def test_an_overlong_justification_is_flagged():
    out = A.true_false_answer({"verdict": "صح", "reason": "كلمة " * 30})
    assert out["ok"] is False


def test_steps_must_be_numbered_without_gaps():
    out = A.step_order([{"order": 1, "text": "أ"}, {"order": 3, "text": "ب"}])
    assert out["ok"] is False and "حلقة مفقودة" in out["verdict"]


def test_ordered_steps_pass():
    assert A.step_order([{"order": 1, "text": "أ"}, {"order": 2, "text": "ب"}])["ok"] is True


def test_a_single_step_is_not_a_solution():
    assert A.step_order([{"order": 1, "text": "أ"}])["ok"] is False


def test_irab_needs_position_ruling_and_mark():
    out = A.irab_answer([{"part": "الموقع"}])
    assert out["ok"] is False and "الحكم" in out["missing"]


def test_irab_out_of_order_is_flagged():
    out = A.irab_answer([{"part": "الحكم"}, {"part": "الموقع"}, {"part": "العلامة"}])
    assert out["ok"] is False


def test_irab_in_order_passes():
    out = A.irab_answer([{"part": "الموقع"}, {"part": "الحكم"}, {"part": "العلامة"},
                         {"part": "السبب"}])
    assert out["ok"] is True


def test_a_witness_without_its_bab_is_refused():
    out = A.witness_placement({"text": "بيت", "position": "١"}, {})
    assert out["ok"] is False and "bab" in out["missing"]


def test_a_witness_answer_without_evidence_face_is_refused():
    out = A.witness_placement({"text": "بيت", "bab": "الاستثناء", "position": "١"}, {})
    assert out["ok"] is False


def test_a_complete_witness_answer_passes():
    out = A.witness_placement({"text": "بيت", "bab": "الاستثناء", "position": "١"},
                              {"evidence_place": "بعد إلا", "evidence_face": "الاستثناء"})
    assert out["ok"] is True


def test_sarf_needs_origin_rule_and_result():
    out = A.sarf_change({"الأصل": "قول"})
    assert out["ok"] is False and "القاعدة" in out["missing"]


def test_a_change_without_a_reason_is_refused():
    out = A.sarf_change({"الأصل": "قول", "القاعدة": "إعلال", "النتيجة": "قال", "changed": True})
    assert out["ok"] is False


def test_a_full_sarf_analysis_passes_with_ordered_steps():
    out = A.sarf_change({"الأصل": "قول", "القاعدة": "إعلال", "النتيجة": "قال",
                         "changed": True, "reason": "تطرف الواو"})
    assert out["ok"] is True and [s["step"] for s in out["steps"]] == list(A.SARF_STEPS)


def test_a_hadith_without_a_curriculum_grade_cannot_be_checked():
    assert A.hadith_grading({"meaning": "أ", "narrator": "ب", "grade": "صحيح"}, {})["ok"] is False


def test_a_hadith_answer_missing_the_narrator_is_refused():
    out = A.hadith_grading({"meaning": "أ", "grade": "صحيح"}, {"grade": "صحيح"})
    assert out["ok"] is False and out["missing"] == ["narrator"]


def test_a_wrong_grade_is_reported():
    out = A.hadith_grading({"meaning": "أ", "narrator": "ب", "grade": "حسن"}, {"grade": "صحيح"})
    assert out["ok"] is False and "صحيح" in out["verdict"]


def test_a_matching_hadith_answer_passes():
    out = A.hadith_grading({"meaning": "أ", "narrator": "ب", "grade": "صحيح"}, {"grade": "صحيح"})
    assert out["ok"] is True


def test_tajweed_needs_rule_letter_and_reason():
    out = A.tajweed_rule({"rule": "إدغام"})
    assert out["ok"] is False and out["missing"] == ["letter", "reason"]


def test_a_complete_tajweed_position_passes():
    assert A.tajweed_rule({"rule": "إدغام", "letter": "ن", "reason": "التقاء المثلين"})["ok"] is True


def test_balagha_needs_type_context_and_beauty():
    out = A.balagha_elements({"النوع": "استعارة"})
    assert out["ok"] is False and "القرينة" in out["missing"]


def test_complete_balagha_elements_pass():
    out = A.balagha_elements({"النوع": "تشبيه", "القرينة": "الكاف", "سر الجمال": "تقوية المعنى"})
    assert out["ok"] is True


def test_literary_analysis_needs_idea_emotion_and_diction():
    out = A.literary_analysis({"idea": "الفخر"})
    assert out["ok"] is False and "emotion" in out["missing"]


def test_an_overlong_literary_analysis_is_flagged():
    out = A.literary_analysis({"idea": "كلمة " * 70, "emotion": "حزن", "diction": "لفظ"})
    assert out["ok"] is False


def test_a_concise_literary_analysis_passes():
    out = A.literary_analysis({"idea": "الفخر", "emotion": "اعتزاز", "diction": "ألفاظ القوة"})
    assert out["ok"] is True


def test_a_comparison_needs_two_madhhabs():
    assert A.madhhab_comparison([{"madhhab": "شافعي"}])["ok"] is False


def test_a_madhhab_missing_its_evidence_is_flagged():
    out = A.madhhab_comparison([{"madhhab": "شافعي", "قول": "أ", "دليل": "ب"},
                                {"madhhab": "مالكي", "قول": "ج"}])
    assert out["ok"] is False and out["gaps"][0]["madhhab"] == "مالكي"


def test_the_preferred_view_must_be_one_of_the_shown():
    out = A.madhhab_comparison([{"madhhab": "شافعي", "قول": "أ", "دليل": "ب"},
                                {"madhhab": "مالكي", "قول": "ج", "دليل": "د"}], preferred="حنبلي")
    assert out["ok"] is False


def test_a_full_comparison_passes():
    out = A.madhhab_comparison([{"madhhab": "شافعي", "قول": "أ", "دليل": "ب"},
                                {"madhhab": "مالكي", "قول": "ج", "دليل": "د"}], preferred="شافعي")
    assert out["ok"] is True
