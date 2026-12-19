from kemet_ext import curriculum_coverage as C

P1 = "p-one"
LONG = "النص الأصلي للفقرة الأولى في الدرس وبيتكلم عن أحكام الطهارة وشروطها بالتفصيل."


def test_normalization_strips_diacritics_and_unifies_letters():
    assert C.normalize("أَحْمَد") == "احمد"


def test_the_same_text_gives_the_same_fingerprint():
    a = C.paragraph_fingerprint("L1", LONG)["id"]
    b = C.paragraph_fingerprint("L1", LONG)["id"]
    assert a == b


def test_a_different_lesson_gives_a_different_fingerprint():
    assert C.paragraph_fingerprint("L1", LONG)["id"] != C.paragraph_fingerprint("L2", LONG)["id"]


def test_an_empty_paragraph_has_no_fingerprint():
    assert C.paragraph_fingerprint("L1", "   ")["ok"] is False


def test_a_lesson_is_split_into_paragraphs():
    out = C.split_paragraphs("L1", LONG + "\n\n" + LONG.replace("الأولى", "التانية"))
    assert out["ok"] is True and len(out["paragraphs"]) == 2


def test_a_short_fragment_is_dropped():
    out = C.split_paragraphs("L1", "قصير")
    assert out["ok"] is False and out["dropped"] == 1


def test_paragraph_ids_are_stable_across_split_runs():
    a = C.split_paragraphs("L1", LONG)["paragraphs"][0]["id"]
    b = C.split_paragraphs("L1", LONG)["paragraphs"][0]["id"]
    assert a == b


def test_a_paragraph_angle_without_a_question_is_reported():
    out = C.question_angles([{"id": P1}], [{"source_ids": [P1], "angle": "تعريف"}])
    assert "استثناء" in out["paragraphs"][0]["missing"]


def test_all_five_angles_covered_leaves_nothing_missing():
    questions = [{"source_ids": [P1], "angle": a} for a in C.ANGLES]
    assert C.question_angles([{"id": P1}], questions)["missing"] == 0


def test_an_orphan_paragraph_is_listed_with_its_lesson():
    out = C.orphan_paragraphs([{"id": P1, "lesson_id": "L1", "text": LONG}], [])
    assert out["ok"] is False and out["orphans"][0]["lesson_id"] == "L1"


def test_an_unpublished_question_does_not_cover_a_paragraph():
    out = C.orphan_paragraphs([{"id": P1, "text": LONG}],
                              [{"source_ids": [P1], "published": False}])
    assert out["ok"] is False


def test_a_linked_paragraph_is_not_an_orphan():
    out = C.orphan_paragraphs([{"id": P1, "text": LONG}], [{"source_ids": [P1]}])
    assert out["ok"] is True


NODES = [
    {"id": "root", "title": "الكتاب", "parent": None},
    {"id": "ch1", "title": "الطهارة", "parent": "root"},
    {"id": "sec1", "title": "الوضوء", "parent": "ch1"},
    {"id": "sec2", "title": "الغسل", "parent": "ch1"},
]


def test_a_branch_with_no_questions_is_listed():
    out = C.branch_questions(NODES, [{"node_id": "sec1"}])
    assert "sec2" in out["empty"]


def test_questions_roll_up_to_their_parents():
    out = C.branch_questions(NODES, [{"node_id": "sec1"}])
    assert out["counts"]["ch1"] == 1


def test_full_coverage_of_branches_passes():
    out = C.branch_questions([{"id": "a", "parent": None}], [{"node_id": "a"}])
    assert out["ok"] is True


def test_a_heading_without_direct_or_inherited_training_is_reported():
    out = C.headings_without_training(NODES, [{"node_id": "sec1"}])
    assert [b["id"] for b in out["bare"]] == ["sec2"]


def test_a_heading_covered_by_a_child_question_is_not_bare():
    out = C.headings_without_training([{"id": "a", "parent": None}, {"id": "b", "parent": "a"}],
                                      [{"node_id": "b"}])
    assert out["ok"] is True


def test_an_evidence_type_in_the_source_with_no_question_is_a_gap():
    out = C.evidence_diversity([{"evidence": "آية"}], ["آية", "حديث"])
    assert out["ok"] is False and out["missing"] == ["حديث"]


def test_an_unknown_evidence_type_is_refused():
    assert C.evidence_diversity([{"evidence": "رأي"}], ["آية"])["ok"] is False


def test_full_evidence_coverage_passes():
    out = C.evidence_diversity([{"evidence": "آية"}, {"evidence": "حديث"}], ["آية", "حديث"])
    assert out["ok"] is True


def test_a_concept_position_without_its_own_question_is_a_gap():
    out = C.concept_positions({"id": "c", "positions": [{"question_id": "q1"}, {}]})
    assert out["ok"] is False and "موضع" in out["verdict"]


def test_a_concept_with_no_positions_cannot_be_measured():
    assert C.concept_positions({"id": "c"})["ok"] is False


def test_a_question_with_only_a_lesson_id_is_blocked():
    out = C.questions_without_source([{"id": "q1", "lesson_id": "L1"}])
    assert out["ok"] is False and out["blocked"] is True


def test_a_question_with_a_page_is_grounded():
    assert C.questions_without_source([{"id": "q1", "page": 12}])["ok"] is True


def test_an_exception_with_no_question_covering_it_is_reported():
    paragraph = {"id": P1, "text": "كل شيء طاهر إلا ما غيّرته نجاسة."}
    assert C.exception_coverage([paragraph], [])["ok"] is False


def test_an_exception_with_a_testing_question_passes():
    paragraph = {"id": P1, "text": "كل شيء طاهر إلا ما غيّرته نجاسة."}
    questions = [{"source_ids": [P1], "angle": "استثناء"}]
    assert C.exception_coverage([paragraph], questions)["ok"] is True


def test_a_question_page_outside_its_chapter_is_a_conflict():
    out = C.chapter_boundary_conflict([{"id": "ch1", "start": 1, "end": 20}],
                                      [{"id": "q1", "chapter_id": "ch1", "page": 55}])
    assert out["ok"] is False and out["conflicts"][0]["page"] == 55


def test_a_question_inside_its_chapter_passes():
    out = C.chapter_boundary_conflict([{"id": "ch1", "start": 1, "end": 20}],
                                      [{"id": "q1", "chapter_id": "ch1", "page": 5}])
    assert out["ok"] is True


def test_a_required_text_with_no_question_is_a_gap():
    assert C.text_coverage([{"id": "t1"}], [])["ok"] is False


def test_a_required_text_with_a_disallowed_question_kind_is_a_gap():
    out = C.text_coverage([{"id": "t1", "allowed_kinds": ["إكمال"]}],
                          [{"text_id": "t1", "kind": "شرح"}])
    assert out["ok"] is False


def test_a_covered_text_passes():
    out = C.text_coverage([{"id": "t1", "allowed_kinds": ["إكمال"]}],
                          [{"text_id": "t1", "kind": "إكمال"}])
    assert out["ok"] is True


def test_a_figure_with_no_question_is_reported():
    out = C.figure_coverage([{"id": "f1", "page": 9, "kind": "جدول"}], [])
    assert out["ok"] is False and out["bare"][0]["page"] == 9


def test_a_linked_figure_passes():
    assert C.figure_coverage([{"id": "f1"}], [{"figure_id": "f1"}])["ok"] is True


def test_a_question_on_a_paragraph_gone_from_the_new_edition_is_drift():
    out = C.edition_drift([{"id": "q1", "source_ids": ["p-old"], "edition": "2026"}],
                          [{"id": "p-new"}], "2026")
    assert out["ok"] is False and out["drift"][0]["paragraph"] == "p-old"


def test_a_question_on_a_paragraph_in_the_new_edition_is_fine():
    out = C.edition_drift([{"id": "q1", "source_ids": ["p1"], "edition": "2026"}],
                          [{"id": "p1"}], "2026")
    assert out["ok"] is True


def test_a_composite_negation_needs_review():
    out = C.negation_review({"stem": "لا يصح الوضوء بغير نية إلا لعذر"})
    assert out["ok"] is False and out["review"] is True


def test_a_single_negation_passes():
    out = C.negation_review({"stem": "لا يصح الوضوء بلا نية"})
    assert out["ok"] is True and out["count"] == 1


def test_negation_inside_a_word_is_not_counted():
    out = C.negation_review({"stem": "الإخلاص شرط"})
    assert out["count"] == 0


def test_negation_across_choices_is_counted():
    out = C.negation_review({"stem": "أي العبارات صحيحة؟", "choices": ["لا", "غير"]})
    assert out["count"] == 2 and out["review"] is True
