from kemet_ext import lesson_levels as L

FULL = {"تأسيسي": "شرح بسيط", "تطبيقي": "أمثلة محلولة", "امتحاني": "نقاط الدرجات"}


def test_one_lesson_has_three_levels():
    out = L.lesson_levels("الوضوء", FULL)
    assert out["ok"] is True and out["order"] == ["تأسيسي", "تطبيقي", "امتحاني"]


def test_a_lesson_without_its_foundation_level_is_refused():
    out = L.lesson_levels("الوضوء", {"تأسيسي": "", "تطبيقي": "أ", "امتحاني": "ب"})
    assert out["ok"] is False and out["missing"] == "تأسيسي"


def test_a_lesson_needs_a_topic():
    assert L.lesson_levels("", FULL)["ok"] is False


def test_the_matching_level_is_shown_first():
    out = L.pick_level(L.lesson_levels("الوضوء", FULL), "امتحاني")
    assert out["first"] == "امتحاني" and out["text"] == "نقاط الدرجات"


def test_the_other_levels_stay_available_for_switching():
    out = L.pick_level(L.lesson_levels("الوضوء", FULL), "تطبيقي")
    assert out["others"] == ["تأسيسي", "امتحاني"]


def test_an_unknown_level_choice_is_refused():
    assert L.pick_level(L.lesson_levels("الوضوء", FULL), "متقدم")["ok"] is False


def test_a_short_question_gets_the_foundation_level():
    assert L.detect_level_from_question("يعني إيه الوضوء؟")["level"] == "تأسيسي"


def test_a_question_with_a_precise_constraint_gets_the_exam_level():
    out = L.detect_level_from_question("ما الفرق بين الشرط والركن مع ذكر الاستثناءات؟")
    assert out["level"] == "امتحاني" and out["advanced"]


def test_a_middling_question_gets_the_applied_level():
    out = L.detect_level_from_question("اشرح لي كيف يتوضأ المريض إذا كان على يده جرح")
    assert out["level"] == "تطبيقي"


def test_level_detection_needs_a_question():
    assert L.detect_level_from_question("")["ok"] is False


def test_an_error_in_the_core_idea_goes_back_to_foundation():
    out = L.detect_level_from_error("أصل المفهوم")
    assert out["level"] == "تأسيسي" and out["repeat_whole_lesson"] is False


def test_an_application_error_stays_at_the_applied_level():
    assert L.detect_level_from_error("تطبيق")["level"] == "تطبيقي"


def test_a_wording_error_gets_the_exam_level():
    out = L.detect_level_from_error("صياغة")
    assert out["level"] == "امتحاني" and "صياغة" in out["focus"]


def test_an_unknown_error_kind_is_refused():
    assert L.detect_level_from_error("تخمين")["ok"] is False


def test_a_rule_is_taught_by_analogy_then_breakdown_then_exception():
    out = L.rule_levels("الشرط لا يصح بدونه العمل", "زي المفتاح للباب", "شرط + مشروط", "النسيان")
    assert out["order"] == ["تشبيه", "تشريح", "استثناءات"]


def test_a_rule_without_exceptions_is_refused():
    out = L.rule_levels("قاعدة", "تشبيه", "تشريح", "")
    assert out["ok"] is False and out["missing"] == ["استثناءات"]


def test_a_repeated_question_lowers_the_level():
    out = L.downgrade_on_repeat("تطبيقي", 3, "نفس الفكرة بمثال تاني")
    assert out["level"] == "تأسيسي" and out["downgraded"] is True


def test_a_first_question_keeps_the_level():
    out = L.downgrade_on_repeat("تطبيقي", 1, "سؤال أول")
    assert out["level"] == "تطبيقي" and out["downgraded"] is False


def test_repeating_the_same_wording_is_refused():
    out = L.downgrade_on_repeat("تطبيقي", 3, "نفس الشرح", ["نفس الشرح"])
    assert out["ok"] is False


def test_the_downgraded_explanation_needs_a_concrete_example():
    out = L.downgrade_on_repeat("امتحاني", 2, "صياغة أبسط")
    assert out["concrete_example_required"] is True


def test_a_problem_can_be_answered_as_an_idea_only():
    out = L.problem_levels("فكرة", idea="المسألة قسمة ثم جمع")
    assert out["ok"] is True and out["with_reasoning"] is False


def test_full_steps_carry_their_reasoning():
    out = L.problem_levels("خطوات", steps="١ اقسم ٢ اجمع")
    assert out["with_reasoning"] is True


def test_a_short_review_solution_is_allowed():
    assert L.problem_levels("اختصار", quick="الجواب ٤٢")["ok"] is True


def test_an_unknown_problem_mode_is_refused():
    assert L.problem_levels("حل كامل")["ok"] is False


def test_a_literature_lesson_layers_meaning_then_beauty_then_writing():
    out = L.literature_levels("نص", "المعنى المباشر", "الصورة وأثرها", "ترتيب الإجابة")
    assert set(out["levels"]) == {"معنى", "جماليات", "صياغة"}


def test_a_literature_lesson_without_its_imagery_level_is_refused():
    out = L.literature_levels("نص", "معنى", "", "صياغة")
    assert out["ok"] is False and out["missing"] == ["جماليات"]


def test_an_aqeedah_lesson_layers_principle_comparison_and_doubt():
    out = L.aqeedah_levels("الأصل", "الفروق", "الشبهة والرد")
    assert set(out["levels"]) == {"أصل", "مقارنة", "شبهة"}


def test_an_aqeedah_lesson_needs_its_principle():
    assert L.aqeedah_levels("", "فروق", "شبهة")["ok"] is False


def test_a_hadith_lesson_layers_meaning_words_and_rulings():
    out = L.hadith_levels("المعنى العام", "المفردات", "الأحكام")
    assert set(out["levels"]) == {"معنى", "مفردات", "أحكام"}


def test_a_hadith_lesson_needs_its_general_meaning():
    assert L.hadith_levels("", "مفردات", "أحكام")["ok"] is False


def test_a_grammar_lesson_layers_rule_application_and_irab():
    out = L.grammar_levels("القاعدة", "أمثلة", "الإعراب")
    assert out["levels"]["إعراب"] == "الإعراب"


def test_a_grammar_lesson_without_irab_is_refused():
    out = L.grammar_levels("القاعدة", "أمثلة", "")
    assert out["ok"] is False and out["missing"] == ["إعراب"]


def test_a_fiqh_lesson_layers_ruling_evidence_and_branches():
    out = L.fiqh_levels("الحكم", "الدليل", "الفروع")
    assert set(out["levels"]) == {"حكم", "دليل", "تفريع"}


def test_a_fiqh_lesson_needs_its_ruling():
    assert L.fiqh_levels("", "دليل", "فروع")["ok"] is False


def test_a_new_chapter_starts_at_the_introductory_level():
    out = L.calibrate_level({"الطهارة": "امتحاني"}, "الصلاة", "الطهارة")
    assert out["start_level"] == "تأسيسي" and out["carry_over"] is False


def test_mastery_does_not_carry_over_between_chapters():
    out = L.calibrate_level({"الطهارة": "امتحاني"}, "الصلاة", "الطهارة")
    assert out["previous_level"] == "امتحاني" and out["raise_after_response"] is True


def test_an_unknown_previous_level_is_refused():
    out = L.calibrate_level({"الطهارة": "خبير"}, "الصلاة", "الطهارة")
    assert out["ok"] is False


def test_calibration_needs_the_new_chapter_name():
    assert L.calibrate_level({}, "", "الطهارة")["ok"] is False


def test_an_open_question_gets_a_short_map():
    out = L.classify_question_shape("اشرح الدرس كله")
    assert out["shape"] == "مفتوح" and out["answer_shape"] == "خريطة منظمة مختصرة"


def test_a_specific_question_gets_a_focused_answer():
    out = L.classify_question_shape("هل النية شرط في الوضوء؟")
    assert out["shape"] == "محدد" and out["answer_shape"] == "إجابة مركزة على النقطة"


def test_question_shape_needs_text():
    assert L.classify_question_shape("")["ok"] is False
