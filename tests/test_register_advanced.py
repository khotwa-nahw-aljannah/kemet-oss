from kemet_ext import register_advanced as A


def test_a_definition_keeps_its_wording_and_adds_a_colloquial_note():
    out = A.define_term("الوضوء", "استعمال ماء طهور في أعضاء مخصوصة", "تغسل أعضائك بماء نضيف")
    assert out["hadd"] == "استعمال ماء طهور في أعضاء مخصوصة" and "بالعامية" in out["text"]


def test_a_definition_without_a_note_is_fusha_only():
    out = A.define_term("الوضوء", "استعمال ماء طهور")
    assert out["ok"] is True and out["has_note"] is False


def test_a_definition_needs_its_wording():
    assert A.define_term("الوضوء", "")["ok"] is False


def test_a_definition_needs_its_term():
    assert A.define_term("", "استعمال ماء طهور")["ok"] is False


def test_every_constraint_in_the_hadd_is_named():
    out = A.explain_constraints("استعمال ماء طهور في أعضاء مخصوصة", ["ماء طهور", "أعضاء مخصوصة"])
    assert out["ok"] is True and out["count"] == 2


def test_a_constraint_missing_from_the_hadd_is_refused():
    out = A.explain_constraints("استعمال ماء طهور", ["نية"])
    assert out["ok"] is False and out["missing"] == ["نية"]


def test_constraint_explanation_needs_a_hadd():
    assert A.explain_constraints("", ["نية"])["ok"] is False


def test_constraint_explanation_needs_parts():
    assert A.explain_constraints("استعمال ماء طهور", [])["ok"] is False


def test_an_irab_ruling_keeps_its_term():
    out = A.explain_irab("مبتدأ", "الاسم اللي بدأنا بيه الجملة")
    assert out["term"] == "مبتدأ" and out["register"] == "فصحى"


def test_an_unknown_irab_term_is_refused():
    assert A.explain_irab("كلمة", "سبب")["ok"] is False


def test_an_irab_ruling_written_colloquially_is_refused():
    assert A.explain_irab("مبتدأ يعني مش", "سبب")["ok"] is False


def test_irab_needs_a_reason():
    assert A.explain_irab("مبتدأ", "")["ok"] is False


def test_a_morphological_reason_keeps_its_term():
    out = A.morphological_reason("اسم فاعل من الثلاثي", "الكلمة جايه على وزن فاعل")
    assert out["register"] == "فصحى" and out["plain"]


def test_a_morphological_reason_needs_both_parts():
    assert A.morphological_reason("اسم فاعل", "")["ok"] is False


def test_a_hadith_stays_separate_from_its_glossary():
    out = A.hadith_with_glossary("إنما الأعمال بالنيات", [("النيات", "اللي في قلبك")])
    assert out["matn"] == "إنما الأعمال بالنيات" and out["glossary"][0]["word"] == "النيات"
    assert out["register"] == "فصحى"


def test_a_hadith_glossary_lists_every_word():
    out = A.hadith_with_glossary("نص", [("أ", "١"), ("ب", "٢")])
    assert len(out["glossary"]) == 2


def test_a_hadith_without_a_glossary_still_works():
    out = A.hadith_with_glossary("نص الحديث", [])
    assert out["ok"] is True and out["glossary"] == []


def test_a_hadith_needs_its_text():
    assert A.hadith_with_glossary("", [])["ok"] is False


def test_a_quoted_curriculum_line_is_labelled_and_fusha():
    out = A.label_source("مقرر", "الوضوء شرط لصحة الصلاة")
    assert out["label"] == "المقرر:" and out["register"] == "فصحى"


def test_an_explanatory_line_is_labelled_and_colloquial():
    out = A.label_source("توضيحي", "يعني من غير وضوء الصلاة مش صح")
    assert out["label"] == "توضيح من المساعد:" and out["register"] == "عامية"


def test_an_unknown_source_kind_is_refused():
    assert A.label_source("مجهول", "نص")["ok"] is False


def test_a_label_needs_text():
    assert A.label_source("مقرر", "")["ok"] is False


def test_an_illah_answer_ends_in_fusha():
    out = A.answer_illah("عشان كده الشرط لازم", "لأن الطهارة شرط لصحة الصلاة")
    assert out["final_register"] == "فصحى" and out["understanding_register"] == "عامية"


def test_a_colloquial_final_answer_is_refused():
    out = A.answer_illah("الفهم", "عشان كده مش صح")
    assert out["ok"] is False and out["register"] == "عامية"


def test_an_illah_answer_needs_both_parts():
    assert A.answer_illah("فهم", "")["ok"] is False


def test_a_division_needs_at_least_two_sections():
    out = A.present_division("الطهارة", [{"name": "وضوء"}, {"name": "غسل"}])
    assert out["ok"] is True and len(out["sections"]) == 2


def test_a_single_section_division_is_refused():
    assert A.present_division("الطهارة", [{"name": "وضوء"}])["ok"] is False


def test_a_duplicate_section_is_refused():
    out = A.present_division("الطهارة", [{"name": "وضوء"}, {"name": "وضوء"}])
    assert out["ok"] is False


def test_a_division_needs_its_rule():
    assert A.present_division("", [{"name": "أ"}, {"name": "ب"}])["ok"] is False


def test_each_division_section_carries_its_colloquial_example():
    out = A.present_division("الطهارة", [("وضوء", "بتغسل وشك وإيديك"), ("غسل", "بتعمم جسمك بالماء")])
    assert out["sections"][0]["example"].startswith("بتغسل")


def test_a_verse_shows_its_shahid_position():
    out = A.quote_verse("وما نيل المطالب بالتمني", "وما نيل المطالب", "يعني مش بالكلام")
    assert out["shahid"] == "وما نيل المطالب" and "الشاهد" in out["text"]


def test_a_shahid_not_in_the_verse_is_refused():
    out = A.quote_verse("وما نيل المطالب بالتمني", "ولا بالتمني", "معنى")
    assert out["ok"] is False


def test_a_verse_needs_its_text():
    assert A.quote_verse("", "شاهد", "معنى")["ok"] is False


def test_a_verse_can_come_without_a_meaning():
    out = A.quote_verse("بيت", "بيت", "")
    assert out["ok"] is True and "meaning" not in out


def test_the_lesson_ends_with_a_fusha_exam_question():
    out = A.end_with_exam_question("الشرح بالعامية", "اذكر شروط صحة الصلاة")
    assert out["question_register"] == "فصحى" and out["explanation_register"] == "عامية"


def test_a_colloquial_training_question_is_refused():
    out = A.end_with_exam_question("شرح", "اذكر الشروط عشان تعرف تصلي")
    assert out["ok"] is False


def test_a_hint_is_colloquial_and_optional():
    out = A.end_with_exam_question("شرح", "اذكر شروط الصلاة", "افتكر النية")
    assert out["hint_register"] == "عامية" and "تلميح" in out["text"]


def test_the_closing_question_needs_both_parts():
    assert A.end_with_exam_question("شرح", "")["ok"] is False


def test_an_abstract_idea_gets_an_everyday_example():
    out = A.everyday_example("الشرط", "زي ما تحتاج مفتاح عشان تفتح بابك")
    assert out["register"] == "عامية" and "مثال من يومك" in out["text"]


def test_an_example_that_repeats_the_idea_is_refused():
    assert A.everyday_example("الشرط", "الشرط")["ok"] is False


def test_an_example_needs_its_idea():
    assert A.everyday_example("", "مثال")["ok"] is False


def test_a_term_is_introduced_in_its_own_letters():
    out = A.introduce_term("الاستصحاب", "يعني تفضل على الأصل لحد ما ييجي دليل")
    assert out["register"] == "فصحى" and out["meaning_register"] == "عامية"


def test_a_term_written_in_latin_letters_is_refused():
    assert A.introduce_term("istishab", "معنى")["ok"] is False


def test_a_term_needs_its_meaning():
    assert A.introduce_term("الاستصحاب", "")["ok"] is False
