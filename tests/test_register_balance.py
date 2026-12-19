from kemet_ext import register_balance as R


def test_a_definition_is_written_in_fusha():
    assert R.pick_register("تعريف")["register"] == "فصحى"


def test_a_guidance_line_is_colloquial():
    assert R.pick_register("توجيه")["register"] == "عامية"


def test_an_exam_question_is_fusha():
    assert R.pick_register("سؤال امتحان")["register"] == "فصحى"


def test_an_unknown_line_kind_is_refused():
    assert R.pick_register("شيء")["ok"] is False


def test_a_mixed_line_is_flagged():
    out = R.mixed_register_warning("يُشترط الطهارة يعني لازم تتوضى")
    assert out["ok"] is False and out["colloquial"] and out["fusha"]


def test_a_single_register_line_passes():
    assert R.mixed_register_warning("يُشترط الطهارة قبل الصلاة")["ok"] is True


def test_register_check_needs_text():
    assert R.mixed_register_warning("")["ok"] is False


def test_the_model_answer_is_fusha():
    out = R.answer_register("إجابة امتحان")
    assert out["register"] == "فصحى"


def test_guidance_is_colloquial():
    assert R.answer_register("توجيه")["register"] == "عامية"


def test_an_unknown_answer_mode_is_refused():
    assert R.answer_register("شرح")["ok"] is False


def test_a_long_problem_is_decoded_in_colloquial():
    out = R.decode_problem("اشترى أحمد عشرين قلمًا بخمسين جنيهًا ثم باع عشرة منهم بربح عشرة جنيهات")
    assert out["needed"] is True and len(out["steps"]) == 3


def test_a_short_problem_needs_no_decoding():
    out = R.decode_problem("احسب الناتج")
    assert out["needed"] is False


def test_decoding_needs_a_problem():
    assert R.decode_problem("")["ok"] is False


def test_pre_exam_review_uses_simplified_fusha():
    out = R.pre_exam_register()
    assert out["register"] == "فصحى مبسطة" and len(out["rules"]) == 3


def test_a_definition_gets_a_colloquial_note():
    out = R.definition_with_note("الوضوء", "استعمال ماء طهور", "تغسل أعضائك بماء نضيف")
    assert "بالعامية" in out["text"]


def test_a_definition_without_a_note_is_fusha_only():
    out = R.definition_with_note("الوضوء", "استعمال ماء طهور")
    assert out["ok"] is True and "بالعامية" not in out["text"]


def test_a_definition_needs_both_parts():
    assert R.definition_with_note("", "تعريف")["ok"] is False


def test_an_error_reason_is_explained_calmly():
    out = R.explain_error_reason("نسيت الشرط", "الشرط بيغيّر الحكم")
    assert out["ok"] is True and out["register"] == "عامية"


def test_a_harsh_reason_is_blocked():
    out = R.explain_error_reason("نسيت الشرط", "إهمال واضح")
    assert out["ok"] is False and out["blocked"] is True


def test_an_error_reason_needs_both_parts():
    assert R.explain_error_reason("خطأ", "")["ok"] is False


def test_a_scientific_term_is_fusha_with_a_colloquial_explanation():
    out = R.science_register("الضغط", "القوة على المساحة")
    assert out["register"] == "مصطلح فصيح + شرح عامي"


def test_an_unknown_term_without_explanation_is_refused():
    assert R.science_register("كلمة")["ok"] is False


def test_a_term_is_required():
    assert R.science_register("")["ok"] is False


def test_a_condition_is_explained_in_colloquial():
    out = R.simplify_condition("الطهارة", "من غيرها الصلاة مش صحيحة")
    assert out["ok"] is True and "يعني إيه" in out["text"]


def test_a_condition_needs_both_parts():
    assert R.simplify_condition("شرط", "")["ok"] is False


def test_a_training_question_keeps_fusha_with_a_colloquial_hint():
    out = R.training_question("اذكر شروط الوضوء", "افتكر النية والترتيب")
    assert out["register"] == "فصحى + تلميح عامي" and "تلميح" in out["text"]


def test_a_training_question_can_have_no_hint():
    out = R.training_question("اذكر شروط الوضوء")
    assert out["ok"] is True and "تلميح" not in out["text"]


def test_a_training_question_is_required():
    assert R.training_question("")["ok"] is False


def test_why_an_option_is_wrong_is_explained():
    out = R.why_wrong_option("سنة", "الوضوء شرط مش سنة")
    assert "مش صح لأن" in out["text"]


def test_an_option_reason_needs_both_parts():
    assert R.why_wrong_option("سنة", "")["ok"] is False


def test_a_quote_keeps_its_fusha_and_its_meaning_is_colloquial():
    out = R.quote_then_meaning("إنما الأعمال بالنيات", "الأعمال بتتحسب حسب النية")
    assert out["ok"] is True and out["text"].startswith("إنما الأعمال")


def test_a_quote_needs_both_parts():
    assert R.quote_then_meaning("شاهد", "")["ok"] is False


def test_a_colloquial_question_gets_colloquial_guidance_and_a_fusha_answer():
    out = R.match_question_language("يعني إيه الوضوء؟")
    assert out["register"] == "عامية" and out["answer_register"] == "فصحى"


def test_a_fusha_question_stays_fusha():
    out = R.match_question_language("ما تعريف الوضوء؟")
    assert out["register"] == "فصحى"


def test_language_matching_needs_a_question():
    assert R.match_question_language("")["ok"] is False


def test_a_matn_stays_in_its_own_words():
    out = R.matn_register("الوضوء شرط لصحة الصلاة")
    assert out["ok"] is True and out["link_register"] == "عامية"


def test_matn_check_needs_text():
    assert R.matn_register("")["ok"] is False


def test_diagnosis_is_colloquial_and_the_correction_is_fusha():
    out = R.diagnose_then_correct("نسيت الشرط", "الوضوء شرط لصحة الصلاة")
    assert out["diagnosis_register"] == "عامية" and out["correction_register"] == "فصحى"


def test_a_blaming_diagnosis_is_blocked():
    out = R.diagnose_then_correct("إهمال", "الوضوء شرط")
    assert out["ok"] is False and out["blocked"] is True


def test_diagnosis_needs_both_parts():
    assert R.diagnose_then_correct("", "تصحيح")["ok"] is False
