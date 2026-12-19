from kemet_ext import essay_structure as S


def test_a_raw_idea_is_turned_into_a_thesis_awaiting_approval():
    out = S.raw_idea_to_thesis("أنا شايف إن الشغل الحرة أحسن من الوظيفة")
    assert out["ask_approval_before_writing"] is True and out["central_claim"] is None


def test_a_too_short_idea_is_refused():
    assert S.raw_idea_to_thesis("فكرة")["ok"] is False


def test_topic_angles_are_generated_and_two_are_chosen():
    out = S.topic_angles("العمل الحر", ["اجتماعية", "أخلاقية"])
    assert out["choose_two"] is True and out["explain_message_difference"] is True


def test_an_unknown_angle_is_refused():
    assert S.topic_angles("موضوع", ["سياسية"])["ok"] is False


def test_one_angle_is_not_enough():
    assert S.topic_angles("موضوع", ["علمية"])["ok"] is False


def test_a_paragraph_plan_runs_from_intro_to_conclusion():
    out = S.paragraph_plan("العمل الحر", ["مقدمة", "عرض", "عرض", "خاتمة"])
    assert out["reorder_allowed"] is True and out["draft_after_approval"] is True


def test_a_plan_without_a_conclusion_is_refused():
    assert S.paragraph_plan("موضوع", ["مقدمة", "عرض"])["ok"] is False


def test_an_unknown_part_function_is_refused():
    assert S.paragraph_plan("موضوع", ["مقدمة", "حشو", "خاتمة"])["ok"] is False


def test_a_plan_needs_parts():
    assert S.paragraph_plan("موضوع", [])["ok"] is False


def test_a_linked_idea_is_suggested_when_it_shares_title_words():
    out = S.idea_validity("العمل الحر يبني مهارات", "العمل الحر")
    assert out["suggested"] == "مرتبطة مباشرة" and out["ask_student_verdict"] is True


def test_an_unrelated_idea_is_suggested_as_out_of_topic():
    out = S.idea_validity("كرة القدم ممتعة", "العمل الحر")
    assert out["suggested"] == "خارجة عن الموضوع"


def test_a_student_verdict_requires_a_reason():
    out = S.idea_validity("فكرة", "عنوان", "مساندة")
    assert out["verdict"] == "مساندة" and out["give_reason"] is True


def test_an_unknown_idea_link_is_refused():
    assert S.idea_validity("فكرة", "عنوان", "ممتازة")["ok"] is False


def test_building_questions_never_write_the_essay_for_the_student():
    out = S.building_questions()
    assert out["write_essay_for_student"] is False and out["questions"] >= 4


def test_building_questions_need_axes():
    assert S.building_questions([])["ok"] is False


def test_identical_paragraph_meanings_are_flagged_as_overlapping():
    out = S.paragraph_diversity(["الصبر", "الصبر", "العمل"])
    assert out["overlapping"] == [[1, 2]] and out["distinct"] is False


def test_distinct_meanings_pass_the_diversity_scale():
    out = S.paragraph_diversity(["الصبر", "العمل"])
    assert out["distinct"] is True and out["suggest_real_difference"] is False


def test_diversity_needs_two_paragraphs():
    assert S.paragraph_diversity(["فقط"])["ok"] is False


def test_axes_are_ordered_from_definition_to_effect():
    out = S.title_to_axes("العمل الحر", ["تعريفه", "مجالاته", "أثره"])
    assert out["order"] == ["التعريف", "الأبعاد العملية", "الأثر"]


def test_two_axes_are_too_few():
    assert S.title_to_axes("موضوع", ["أ", "ب"])["ok"] is False


def test_six_axes_are_too_many():
    assert S.title_to_axes("موضوع", list("أبجدهو"))["ok"] is False


def test_topic_boundaries_exclude_what_is_outside():
    out = S.topic_boundaries("العمل الحر", ["تعريفه", "مجالاته"], ["كرة القدم"])
    assert out["exclude"] == ["كرة القدم"]


def test_boundaries_need_something_inside():
    assert S.topic_boundaries("موضوع", [], ["خارج"])["ok"] is False


def test_a_contextual_opening_must_link_to_the_topic():
    out = S.contextual_opening("في عصر الإنترنت توسعت فرص العمل")
    assert out["must_link_to_topic"] is True


def test_an_opening_needs_context():
    assert S.contextual_opening("")["ok"] is False


def test_an_intro_that_shares_title_words_fits():
    out = S.intro_fits_title("العمل الحر صار خيارًا لكثير من الشباب", "العمل الحر")
    assert out["fits"] is True and out["explain_drift"] is False


def test_a_drifting_intro_is_explained():
    out = S.intro_fits_title("منذ قديم الزمان كان الناس يزرعون", "العمل الحر")
    assert out["fits"] is False and out["explain_drift"] is True


def test_a_consumed_opening_is_flagged_with_an_alternative():
    out = S.cliched_opening("منذ قديم الزمان والناس يتحدثون عن العمل", ["منذ قديم الزمان"])
    assert out["tired"] is True and out["suggest_direct_alternative"] is True


def test_an_opening_check_needs_the_cliche_list():
    assert S.cliched_opening("جملة", [])["ok"] is False


def test_a_conclusion_builds_on_the_result():
    out = S.conclusion_of_result("العمل الحر يحتاج تنظيمًا")
    assert out["builds_on_result"] is True


def test_a_conclusion_needs_a_claim():
    assert S.conclusion_of_result("")["ok"] is False


def test_a_conclusion_repeating_the_intro_is_caught():
    out = S.intro_repeated_in_conclusion(
        "العمل الحر صار خيارًا لكثير من الشباب اليوم",
        "العمل الحر صار خيارًا لكثير من الشباب اليوم فعلاً")
    assert out["repeats"] is True


def test_a_fresh_conclusion_does_not_repeat_the_intro():
    out = S.intro_repeated_in_conclusion("العمل الحر خيار جديد", "وهكذا يظهر أثر التنظيم")
    assert out["repeats"] is False


def test_an_incomplete_intro_names_its_missing_elements():
    out = S.completeness("تمهيد عن العمل الحر", "مقدمة", ["تمهيد", "سؤال"])
    assert out["missing"] == ["سؤال"] and out["complete"] is False


def test_a_complete_conclusion_passes():
    out = S.completeness("ختامًا: تمهيد ثم سؤال", "خاتمة", ["تمهيد", "سؤال"])
    assert out["complete"] is True


def test_completeness_needs_a_valid_part_kind():
    assert S.completeness("نص", "عرض", ["عنصر"])["ok"] is False


def test_a_detached_intro_is_flagged_as_needing_a_bridge():
    out = S.detached_intro("الحديث عن الزراعة القديمة", "العمل الحر وتنظيمه")
    assert out["detached"] is True and out["bridge_needed"] is True


def test_a_connected_intro_passes():
    out = S.detached_intro("العمل الحر وتنظيمه", "العمل الحر يحتاج خطة")
    assert out["detached"] is False


def test_an_orphan_paragraph_is_detected():
    out = S.orphan_paragraph("كرة القدم رياضة جماعية", ["العمل الحر يحتاج خطة"])
    assert out["orphan"] is True and out["suggest_link"] is True


def test_a_linked_paragraph_passes():
    out = S.orphan_paragraph("العمل الحر يحتاج خطة", ["العمل الحر خيار جديد"])
    assert out["orphan"] is False


def test_an_orphan_check_needs_neighbours():
    assert S.orphan_paragraph("فقرة", [])["ok"] is False


def test_a_transition_is_asked_from_the_student():
    out = S.transition_sentence("العمل الحر مفيد", "لكنه يحتاج تنظيمًا")
    assert out["ask_student_writes"] is True


def test_a_transition_needs_both_paragraphs():
    assert S.transition_sentence("فقرة", "")["ok"] is False


def test_the_referral_map_counts_paragraphs_and_references():
    out = S.referral_map(["أ", "ب", "ج"], ["أ←ب", "ب←ج"])
    assert out["references"] == 2 and out["dangling"] is False


def test_more_references_than_links_is_dangling():
    out = S.referral_map(["أ", "ب"], ["أ←ب", "أ←ج", "ب←ج"])
    assert out["dangling"] is True


def test_the_referral_map_needs_two_paragraphs():
    assert S.referral_map(["أ"], [])["ok"] is False
