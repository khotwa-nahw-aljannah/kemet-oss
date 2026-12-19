from kemet_ext import study_bridge as S


def test_a_paper_card_prints_a_valid_code():
    out = S.paper_review_card("#AZ-N12", "نقطة عالقة")
    assert out["printable"] is True and out["code"] == "#AZ-N12"


def test_a_malformed_code_is_refused():
    out = S.paper_review_card("az12")
    assert out["ok"] is False and out["example"] == "#AZ-N12"


def test_a_card_needs_a_code():
    assert S.paper_review_card("")["ok"] is False


def test_a_known_code_retrieves_its_steps():
    out = S.retrieve_by_code("#AZ-N12", {"#AZ-N12": {"steps": ["خطوة"]}})
    assert out["found"] is True and out["steps_and_explanation"] is True


def test_an_unknown_code_is_reported_as_unregistered():
    out = S.retrieve_by_code("#AZ-N99", {})
    assert out["found"] is False and out["message"] == "الكود غير مسجَّل"


def test_without_a_registry_the_code_asks_for_one():
    out = S.retrieve_by_code("#AZ-N12")
    assert out["ask_registry"] is True


def test_retrieving_needs_a_valid_code():
    assert S.retrieve_by_code("12")["ok"] is False


def test_a_long_explanation_needs_shortening():
    out = S.simpler_explanation(" ".join(["كلمة"] * 40), 25)
    assert out["needs_shortening"] is True and out["drop_examples"] is True


def test_a_short_explanation_needs_no_shortening():
    out = S.simpler_explanation("شرح قصير", 25)
    assert out["needs_shortening"] is False and out["core_meaning_only"] is True


def test_a_tiny_word_limit_is_refused():
    assert S.simpler_explanation("نص", 2)["ok"] is False


def test_a_question_without_its_identity_asks_for_it():
    out = S.curriculum_match("ما إعراب الفاعل؟")
    assert out["ask_identity"] is True and "grade" in out["missing"]


def test_a_linked_question_asks_for_the_approved_answer():
    out = S.curriculum_match("سؤال", "الثالث الثانوي", "أزهر", "نحو", "الفاعل")
    assert out["ask_approved"] is True and out["reject_mixed_curricula"] is True


def test_an_approved_answer_keeps_the_question_in_curriculum():
    out = S.curriculum_match("سؤال", "ثالث", "أزهر", "نحو", "الفاعل", "مرفوع")
    assert out["approved_answer"] == "مرفوع" and out["outside_curriculum"] is False


def test_mixing_two_curricula_is_refused():
    out = S.reject_mixed_curricula({"grade": "ثالث", "subject": "نحو"},
                                   {"grade": "ثاني", "subject": "نحو"})
    assert out["mixed"] is True and out["refuse"] is True


def test_one_curriculum_is_not_mixed():
    out = S.reject_mixed_curricula({"grade": "ثالث"}, {"grade": "ثالث"})
    assert out["mixed"] is False


def test_the_matn_index_needs_the_prescribed_text():
    out = S.matn_index("المبتدأ مرفوع")
    assert out["ok"] is False and out["ask_matn"] is True


def test_the_matn_index_links_the_rule_to_the_matn_and_asks_for_a_reference():
    out = S.matn_index("المبتدأ مرفوع", "المبتدأ مرفوع والخبر منصوب", "شرح مختصر")
    assert out["from_prescribed_matn"] is True and out["needs_reference"] is True


def test_the_matn_index_records_the_reference():
    out = S.matn_index("قاعدة", "نص", "شرح", "باب المرفوعات / البيت ٣")
    assert out["needs_reference"] is False


def test_two_madhhab_positions_show_ruling_evidence_and_difference():
    out = S.madhhab_compare("مسألة", "شافعي", [
        {"school": "شافعي", "ruling": "أ", "evidence": "د١"},
        {"school": "حنفي", "ruling": "ب", "evidence": "د٢"}])
    assert out["show_ruling_evidence_difference"] is True
    assert out["no_personal_tarjih"] is True and out["others"][0]["school"] == "حنفي"


def test_one_position_is_not_a_comparison():
    assert S.madhhab_compare("مسألة", "", [{"school": "حنفي", "ruling": "أ"}])["ok"] is False


def test_an_unknown_student_school_is_refused():
    out = S.madhhab_compare("مسألة", "ظاهري", [
        {"school": "شافعي", "ruling": "أ"}, {"school": "حنفي", "ruling": "ب"}])
    assert out["ok"] is False and out["school"] == "ظاهري"


def test_a_madhhab_comparison_needs_an_issue():
    assert S.madhhab_compare("", "", [{"ruling": "أ"}, {"ruling": "ب"}])["ok"] is False
