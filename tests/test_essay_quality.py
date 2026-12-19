from kemet_ext import essay_quality as Q


def test_the_examiner_criteria_cover_four_axes():
    out = Q.examiner_criteria({"الفكرة": 7, "التنظيم": 6, "الأسلوب": 8, "السلامة اللغوية": 5})
    assert out["all_covered"] is True and out["average"] == 6.5


def test_a_missing_criterion_is_listed():
    out = Q.examiner_criteria({"الفكرة": 7})
    assert out["missing"] == ["التنظيم", "الأسلوب", "السلامة اللغوية"]


def test_an_unknown_criterion_is_refused():
    assert Q.examiner_criteria({"الخط": 7})["ok"] is False


def test_a_criterion_score_outside_the_range_is_refused():
    assert Q.examiner_criteria({"الفكرة": 12})["ok"] is False


def test_two_versions_are_compared_with_their_lengths():
    out = Q.exam_vs_literary("العمل الحر مفيد.", "العمل الحر باب رزق يفتحه الشاب بيده.")
    assert out["exam_len"] < out["literary_len"] and out["explain_difference"] is True


def test_identical_versions_are_refused():
    assert Q.exam_vs_literary("نص", "نص")["ok"] is False


def test_a_direct_answer_is_confirmed_by_the_task_verb():
    out = Q.direct_answer("اذكر سببين للعمل الحر: الأول كذا", "اذكر")
    assert out["direct"] is True


def test_an_indirect_answer_asks_for_directness():
    out = Q.direct_answer("العمل الحر موضوع مهم", "اذكر")
    assert out["direct"] is False and out["ask_for_direct"] is True


def test_meaning_density_falls_with_filler():
    out = Q.meaning_density("في الحقيقة وبصراحة العمل الحر مفيد", ["في الحقيقة", "بصراحة"])
    assert out["dense"] is False and out["filler_hits"] == 2


def test_dense_text_passes():
    out = Q.meaning_density("العمل الحر يبني المهارات", ["في الحقيقة"])
    assert out["dense"] is True


def test_missing_elements_are_listed():
    out = Q.elements_completeness("العمل الحر", ["العمل الحر", "التنظيم"])
    assert out["missing"] == ["التنظيم"] and out["complete"] is False


def test_imprecise_phrasing_is_flagged():
    out = Q.idea_precision("العمل الحر شيء جميل جدًا", ["شيء", "جميل جدًا"])
    assert out["precise"] is False and len(out["vague"]) == 2


def test_precise_phrasing_passes():
    out = Q.idea_precision("العمل الحر يبني المهارات", ["شيء"])
    assert out["precise"] is True


def test_a_missing_stance_is_asked_for():
    out = Q.stance_clarity("مقال عن العمل الحر")
    assert out["ask_stance"] is True and out["clear"] is False


def test_a_stated_stance_is_clear():
    out = Q.stance_clarity("مقال", "متوازن")
    assert out["clear"] is True


def test_an_unknown_stance_is_refused():
    assert Q.stance_clarity("مقال", "غاضب")["ok"] is False


def test_filler_sentences_earn_no_credit():
    out = Q.no_credit_talk("العمل الحر مفيد. الكلام يطول عن هذا الموضوع كثيرًا.", ["الكلام يطول"])
    assert out["clean"] is False and out["no_credit"] == ["الكلام يطول"]


def test_clean_essay_has_no_filler():
    out = Q.no_credit_talk("العمل الحر مفيد", ["الكلام يطول"])
    assert out["clean"] is True


def test_a_stable_level_across_paragraphs_passes():
    out = Q.level_stability([7, 7.5, 6.5])
    assert out["stable"] is True and out["spread"] == 1.0


def test_an_unstable_level_is_flagged():
    out = Q.level_stability([9, 4])
    assert out["stable"] is False


def test_level_stability_needs_two_paragraphs():
    assert Q.level_stability([7])["ok"] is False


def test_a_formal_register_fits_the_examiner():
    out = Q.examiner_fit("نص فصيح", "فصيح مدرسي")
    assert out["fits_examiner"] is True


def test_a_colloquial_register_does_not_fit():
    out = Q.examiner_fit("نص", "عامي")
    assert out["fits_examiner"] is False


def test_an_unknown_register_is_refused():
    assert Q.examiner_fit("نص", "شعري")["ok"] is False


def test_an_azhari_objective_topic_keeps_the_level_and_invents_no_text():
    out = Q.topic_kind("أزهرية موضوعية", "العمل الحر")
    assert out["no_fabricated_nass"] is True and out["keep_level"] == "الثانوية الأزهرية"


def test_a_contemporary_issue_topic_is_accepted():
    out = Q.topic_kind("قضايا معاصرة", "الذكاء الاصطناعي")
    assert out["kind"] == "قضايا معاصرة"


def test_an_unknown_topic_kind_is_refused():
    assert Q.topic_kind("شعر", "موضوع")["ok"] is False


def test_evidence_is_scored_against_the_claim():
    out = Q.evidence_selection("العمل الحر يبني المهارات", ["العمل الحر يوسع الخبرة", "كرة القدم"])
    assert out["candidates"][0]["relevant"] is True
    assert out["candidates"][1]["relevant"] is False
    assert out["verify_source"] is True


def test_evidence_selection_needs_candidates():
    assert Q.evidence_selection("دعوى", [])["ok"] is False


def test_fact_and_opinion_are_paired():
    out = Q.fact_or_opinion(["ارتفع العدد", "هذا أفضل"], ["حقيقة", "رأي"])
    assert out["opinions"] == ["هذا أفضل"]


def test_every_sentence_needs_a_verdict():
    assert Q.fact_or_opinion(["أ", "ب"], ["حقيقة"])["ok"] is False


def test_an_unknown_verdict_is_refused():
    assert Q.fact_or_opinion(["أ"], ["تخمين"])["ok"] is False


def test_absolute_generalisation_is_flagged():
    out = Q.generalisation_safety("كل الشباب يحبون العمل الحر", ["كل", "جميع"])
    assert out["safe"] is False and out["absolute_terms"] == ["كل"]


def test_a_qualified_claim_is_safe():
    out = Q.generalisation_safety("بعض الشباب يفضلون العمل الحر", ["كل"])
    assert out["safe"] is True


def test_the_answer_is_written_in_paragraphs_not_the_question_restated():
    out = Q.question_to_answer("اذكر فوائد العمل الحر", "من فوائده بناء المهارات")
    assert out["answer_in_paragraphs"] is True and out["no_restating_question"] is True


def test_restating_the_question_is_flagged():
    out = Q.question_to_answer("اذكر فوائد العمل الحر", "اذكر فوائد العمل الحر")
    assert out["no_restating_question"] is False


def test_the_hidden_angle_is_what_the_question_did_not_say():
    out = Q.hidden_angle("العمل الحر", ["العمل الحر", "المسؤولية", "الاستقرار"])
    assert out["explicit"] == ["العمل الحر"]
    assert out["hidden"] == ["المسؤولية", "الاستقرار"]


def test_a_grading_decision_declares_its_standard_and_no_official_grade():
    out = Q.grading_decision("مقال", {"الفكرة": 6, "التنظيم": 6, "الأسلوب": 6, "السلامة اللغوية": 6})
    assert out["decision"] == "ناجح" and out["official_grade"] is False


def test_a_weak_essay_needs_redoing():
    out = Q.grading_decision("مقال", {"الفكرة": 3})
    assert out["decision"] == "يحتاج إعادة"


def test_two_drafts_are_compared_by_change_ratio():
    out = Q.compare_drafts("العمل الحر يحتاج تنظيمًا", "العمل الحر باب رزق")
    assert out["changed_ratio"] >= 0.5


def test_draft_comparison_needs_two_drafts():
    assert Q.compare_drafts("مسودة", "")["ok"] is False


def test_a_weak_paragraph_is_rewritten_by_the_student():
    out = Q.rewrite_weak_paragraph("فقرة ضعيفة", ["ترتيب", "تكرار"])
    assert out["student_rewrites"] is True and out["keep_idea"] is True


def test_rewriting_needs_named_problems():
    assert Q.rewrite_weak_paragraph("فقرة", [])["ok"] is False


def test_correction_keeps_the_student_voice():
    out = Q.correct_without_rewriting("نص الطالب", ["أعد ترتيب الجملة الثانية"])
    assert out["rewritten"] is False and out["student_keeps_voice"] is True


def test_correction_needs_notes():
    assert Q.correct_without_rewriting("نص", [])["ok"] is False


def test_the_final_version_is_checked_against_earlier_claims():
    out = Q.final_consistency("العمل الحر يحتاج تنظيمًا", ["العمل الحر", "الوظيفة"])
    assert out["missing"] == ["الوظيفة"] and out["consistent"] is False


def test_full_simulation_needs_stages():
    assert Q.full_essay_simulation("عنوان", ["مرحلة"])["ok"] is False


def test_full_simulation_keeps_the_student_writing():
    out = Q.full_essay_simulation("العمل الحر", ["مخطط", "مسودة", "مراجعة"])
    assert out["student_writes"] is True


def test_a_readiness_report_lists_failed_checks():
    out = Q.readiness_report("العمل الحر", {"مقدمة": True, "خاتمة": False})
    assert out["ready"] is False and out["failed"] == ["خاتمة"]


def test_a_ready_essay_passes_all_checks():
    out = Q.readiness_report("العمل الحر", {"مقدمة": True})
    assert out["ready"] is True
