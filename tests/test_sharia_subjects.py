from kemet_ext import sharia_subjects as S


def test_a_contemporary_case_without_a_ruling_stays_outside_the_curriculum():
    out = S.contemporary_case("واقعة معاصرة")
    assert out["no_guess"] is True and out["outside_curriculum"] is True


def test_a_contemporary_case_with_a_ruling_is_inside_the_curriculum():
    out = S.contemporary_case("واقعة", "المعاملات", "الجواز")
    assert out["outside_curriculum"] is False


def test_a_ruling_kind_requires_an_example():
    out = S.ruling_kind("ندب")
    assert out["example_required"] is True and out["from_curriculum"] is True


def test_an_unknown_ruling_kind_is_refused():
    assert S.ruling_kind("تحريم")["ok"] is False


def test_a_sentence_without_a_place_needs_its_reason():
    out = S.sentence_place("جملة", False)
    assert out["reason_required"] is True


def test_a_sentence_with_a_place_needs_no_reason():
    out = S.sentence_place("جملة", True)
    assert out["reason_required"] is False


def test_a_tajweed_group_lists_its_letters():
    out = S.tajweed_group("إدغام")
    assert out["letters"] == ["يرملون"] and out["no_mixing"] is True


def test_an_unknown_tajweed_group_is_refused():
    assert S.tajweed_group("تسهيل")["ok"] is False


def test_repeated_patterns_keep_the_idea_and_change_the_form():
    out = S.repeated_patterns([{"form": "علل", "idea": "النية"},
                               {"form": "اذكر", "idea": "النية"}])
    assert out["stable_idea_changing_form"] is True
    assert out["repeated"]["النية"] == ["علل", "اذكر"]


def test_pattern_detection_needs_questions():
    assert S.repeated_patterns([])["ok"] is False


def test_the_model_paper_covers_branches_and_logs_the_session():
    out = S.model_paper([{"branch": "الفقه", "questions": 4},
                         {"branch": "التوحيد", "questions": 2}])
    assert out["total"] == 6 and out["session_log"] is True and out["balanced"] is True


def test_a_model_paper_needs_branches():
    assert S.model_paper([])["ok"] is False


def test_comparing_to_the_model_names_the_missing_element():
    out = S.compare_to_model(["الحكم"], ["الحكم", "الدليل"])
    assert out["missing"] == ["الدليل"] and out["side_by_side"] is True


def test_comparing_needs_model_elements():
    assert S.compare_to_model(["أ"], [])["ok"] is False


def test_compound_model_questions_are_split_into_lines():
    out = S.compound_in_models("سؤال مركب", ["مطلب أول", "مطلب ثانٍ"])
    assert out["line_each"] is True and out["full_coverage"] is True


def test_a_compound_model_question_needs_two_demands():
    assert S.compound_in_models("سؤال", ["واحد"])["ok"] is False
