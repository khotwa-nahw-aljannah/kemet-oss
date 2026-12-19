from kemet_ext import essay_argument as A


def test_a_paragraph_is_built_around_one_nucleus():
    out = A.paragraph_from_nucleus("العمل الحر يحتاج تنظيمًا", ["تفسير: لأنه بلا خطة يتشتت"])
    assert out["nucleus_rules"] is True and out["kinds"] == ["تفسير"]


def test_a_paragraph_needs_a_nucleus():
    assert A.paragraph_from_nucleus("")["ok"] is False


def test_an_expansion_that_repeats_the_idea_is_refused():
    out = A.controlled_expansion("العمل الحر يحتاج تنظيمًا واضحًا",
                                 ["العمل الحر يحتاج تنظيمًا واضحًا جدًا",
                                  "مثال: مصمم ينظم ساعاته"])
    assert out["repeated"] and out["accepted"] == ["مثال: مصمم ينظم ساعاته"]


def test_expansion_needs_added_sentences():
    assert A.controlled_expansion("فكرة", [])["ok"] is False


def test_a_draft_that_never_touches_the_title_word_is_flagged():
    out = A.missing_pivot("العمل الحر", "الحديث عن الزراعة والصناعة")
    assert out["answered"] is False and out["needs_direct_treatment"] is True


def test_a_draft_that_answers_the_title_passes():
    out = A.missing_pivot("العمل الحر", "العمل الحر خيار يحتاج تنظيمًا")
    assert out["answered"] is True


def test_the_pivot_check_needs_both_sides():
    assert A.missing_pivot("عنوان", "")["ok"] is False


def test_an_opinion_needs_two_linked_reasons():
    out = A.justified_opinion("العمل الحر أفضل للشباب", ["لأنه يبني مهارات", "لأنه يوسع الفرص"])
    assert len(out["reasons"]) == 2 and out["linked"]


def test_an_unlinked_reason_is_listed():
    out = A.justified_opinion("العمل الحر أفضل", ["العمل الحر يبني مهارات", "كرة القدم ممتعة"])
    assert out["unlinked"] == ["كرة القدم ممتعة"]


def test_one_reason_is_not_enough_for_a_justified_opinion():
    assert A.justified_opinion("رأي", ["سبب واحد"])["ok"] is False


def test_a_cause_effect_plan_sequences_causes_then_effects():
    out = A.cause_effect_plan("البطالة", ["ضعف المهارات"], ["تراجع الدخل"])
    assert out["sequence"] == ["ضعف المهارات", "تراجع الدخل"]
    assert out["direct_and_indirect"] is True


def test_a_cause_effect_plan_needs_effects():
    assert A.cause_effect_plan("ظاهرة", ["سبب"], [])["ok"] is False


def test_the_solutions_paragraph_matches_solutions_to_the_problem():
    out = A.solutions_paragraph("ضعف المهارات", ["تدريب", "إرشاد"])
    assert out["match_each_to_problem"] is True


def test_solutions_need_a_problem():
    assert A.solutions_paragraph("", ["حل"])["ok"] is False


def test_the_strongest_claim_comes_last():
    out = A.argumentative_order(["حجة أولى", "حجة ثانية"], "النتيجة")
    assert out["strongest_last"] is True


def test_one_claim_is_not_an_argument():
    assert A.argumentative_order(["حجة"])["ok"] is False


def test_a_claim_without_support_is_flagged():
    out = A.claim_without_support("العمل الحر يقلل البطالة")
    assert out["unsupported"] is True and out["ask_for_evidence"] is True


def test_a_supported_claim_passes():
    out = A.claim_without_support("العمل الحر يقلل البطالة", ["تقرير الجهاز القومي"])
    assert out["unsupported"] is False


def test_a_missing_link_between_evidence_and_result_is_asked_for():
    out = A.evidence_to_result("٦٠٪ من الشباب يعملون حرًا", "العمل الحر شائع")
    assert out["ask_link"] is True


def test_a_given_link_closes_the_gap():
    out = A.evidence_to_result("٦٠٪", "شائع", "النسبة تدل على الانتشار")
    assert out["ask_link"] is False


def test_a_repeated_term_is_flagged():
    out = A.terminology_consistency(["العمل الحر", "العمل الحر"])
    assert out["consistent"] is False and out["repeated_forms"] == ["العمل الحر"]


def test_distinct_terms_are_consistent():
    out = A.terminology_consistency(["العمل الحر", "الوظيفة"])
    assert out["consistent"] is True


def test_a_long_sentence_is_ready_to_split():
    out = A.untangle_long_sentence("جملة طويلة جدًا فيها معان كثيرة", ["جزء أول", "جزء ثان"])
    assert out["split_ready"] is True and out["words"] > 3


def test_splitting_needs_at_least_two_clauses():
    assert A.untangle_long_sentence("جملة", ["جزء"])["ok"] is False


def test_opposing_stances_are_detected():
    out = A.contradictory_paragraphs("العمل الحر نافع", "العمل الحر ليس نافعًا", ["مؤيد", "معارض"])
    assert out["contradicts"] is True


def test_negation_mismatch_flags_contradiction_and_asks_the_stance():
    out = A.contradictory_paragraphs("العمل الحر نافع للشباب", "العمل الحر لا يصلح لكل أحد")
    assert out["contradicts"] is True and out["ask_student_stance"] is True


def test_two_positive_paragraphs_do_not_contradict():
    out = A.contradictory_paragraphs("العمل الحر نافع", "العمل الحر مفيد")
    assert out["contradicts"] is False
