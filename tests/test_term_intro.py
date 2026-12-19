from kemet_ext import term_intro as T


def test_a_new_term_is_detected_on_first_use():
    out = T.is_first_mention("الاستصحاب", ["الوضوء", "النية"])
    assert out["first_mention"] is True and out["needs_explanation"] is True


def test_a_known_term_is_not_explained_again():
    out = T.is_first_mention("الوضوء", ["الوضوء"])
    assert out["first_mention"] is False and out["needs_explanation"] is False


def test_first_mention_needs_a_term():
    assert T.is_first_mention("")["ok"] is False


def test_a_sharia_term_is_linked_to_its_linguistic_meaning():
    out = T.sharia_term("الطهارة", "النظافة", "رفع الحدث وإزالة الخبث")
    assert "في اللغة" in out["text"] and "واصطلاحًا" in out["text"]


def test_a_sharia_term_needs_both_its_meanings():
    assert T.sharia_term("الطهارة", "النظافة", "")["ok"] is False


def test_a_grammar_term_is_shown_in_a_clear_sentence_first():
    out = T.grammar_term("الاشتغال", "زيدًا أكرمته", "اسم يتقدم ويشتغل عنه عامل")
    assert out["text"].startswith("مثال:") and out["family"] == "نحوي"


def test_a_grammar_term_needs_its_example():
    assert T.grammar_term("الاشتغال", "", "شرح")["ok"] is False


def test_a_science_term_is_tied_to_what_it_measures():
    out = T.science_term("الضغط", "القوة على المساحة", "باسكال")
    assert out["unit"] == "باسكال" and "يقيس" in out["text"]


def test_a_science_term_can_come_without_a_unit():
    out = T.science_term("الضغط", "القوة على المساحة")
    assert out["ok"] is True and "unit" not in out


def test_a_science_term_needs_its_quantity():
    assert T.science_term("الضغط", "")["ok"] is False


def test_a_new_term_gets_its_own_highlighted_line():
    out = T.highlight_new_term("الاستصحاب", "والاستصحاب أصل من الأصول", "البقاء على الأصل")
    assert out["standalone"] is True and out["line"].startswith("**الاستصحاب**")


def test_a_term_not_in_the_explanation_is_refused():
    out = T.highlight_new_term("الاستصحاب", "الكلام عن الوضوء", "شرح")
    assert out["ok"] is False


def test_a_highlight_needs_its_context():
    assert T.highlight_new_term("الاستصحاب", "", "شرح")["ok"] is False


def test_a_logic_term_is_explained_by_everyday_thinking():
    out = T.logic_term("التلازم", "لو السماء مطر يبقى الأرض مبتلة", "الشرط والجواب")
    assert out["family"] == "منطقي" and "وفي المقرر" in out["text"]


def test_a_logic_term_can_stay_with_the_everyday_example():
    out = T.logic_term("الحد", "زي ما تحدد حدود أوضتك")
    assert out["ok"] is True and "curriculum" not in out


def test_a_logic_term_needs_its_example():
    assert T.logic_term("الحد", "")["ok"] is False


def test_a_similar_term_is_separated_by_its_real_difference():
    out = T.distinguish_term("الفرض", "الواجب", "الفرض يأثم تاركه والواجب أقل")
    assert out["similar"] == "الواجب" and "غير" in out["text"]


def test_the_same_term_cannot_be_its_own_similar():
    assert T.distinguish_term("الفرض", "الفرض", "فرق")["ok"] is False


def test_distinguishing_needs_both_terms():
    assert T.distinguish_term("الفرض", "", "فرق")["ok"] is False


def test_a_sarf_term_shows_the_word_before_and_after():
    out = T.sarf_term("الإعلال", "قال", "قول")
    assert out["before"] == "قال" and out["after"] == "قول"


def test_identical_before_and_after_is_refused():
    assert T.sarf_term("الإعلال", "قال", "قال")["ok"] is False


def test_a_sarf_term_needs_both_images():
    assert T.sarf_term("الإعلال", "قال", "")["ok"] is False


def test_a_plain_definition_has_no_hard_words():
    out = T.plain_definition("الشرط", "ما يتوقف عليه وجود الشيء", ["المشروط"])
    assert out["ok"] is True and out["plain"] is True


def test_a_definition_using_another_hard_word_is_refused():
    out = T.plain_definition("الشرط", "ما يتوقف عليه المشروط", ["المشروط"])
    assert out["ok"] is False and out["hard"] == ["المشروط"]


def test_a_definition_needs_its_text():
    assert T.plain_definition("الشرط", "")["ok"] is False


def test_a_term_is_introduced_with_its_constraint():
    out = T.term_with_constraint("المسح", "بعد تعذر الغسل")
    assert "بشرط" in out["text"]


def test_a_term_without_its_constraint_is_refused():
    assert T.term_with_constraint("المسح", "")["ok"] is False


def test_a_term_inside_a_question_is_explained_before_the_steps():
    out = T.term_in_question("الممنوع من الصرف", "ما لا يقبل التنوين", ["أعرب"])
    assert out["order"][0] == "توضيح المصطلح" and out["steps"] == ["أعرب"]


def test_a_term_in_a_question_needs_its_meaning():
    assert T.term_in_question("الممنوع من الصرف", "")["ok"] is False


def test_an_unclear_term_is_explained_again_differently():
    out = T.re_explain("الاستصحاب", "البقاء على الأصل", "مثال عملي", "زي ما تفضل على رأيك لحد الدليل")
    assert out["mode"] == "مثال عملي" and out["ok"] is True


def test_repeating_the_first_explanation_is_refused():
    out = T.re_explain("الاستصحاب", "البقاء على الأصل", "مقارنة مباشرة", "البقاء على الأصل")
    assert out["ok"] is False


def test_an_unknown_re_explain_mode_is_refused():
    assert T.re_explain("الاستصحاب", "أ", "أطول", "ب")["ok"] is False


def test_a_physical_term_describes_what_actually_happens():
    out = T.physical_term("التبخر", "الجزيئات بتاخد حرارة وتفصل عن بعض")
    assert out["family"] == "علمي" and "بيحصل فعليًا" in out["text"]


def test_a_physical_term_needs_its_process():
    assert T.physical_term("التبخر", "")["ok"] is False


def test_a_grammar_term_shows_its_effect_on_the_word_ending():
    out = T.irab_effect_term("كان", "ترفع المبتدأ وتنصب الخبر", "كان الجو جميلًا")
    assert "أثره" in out["text"] and out["family"] == "نحوي"


def test_an_effect_example_must_show_the_term():
    out = T.irab_effect_term("كان", "ترفع", "الجو جميل")
    assert out["ok"] is False


def test_an_effect_term_needs_its_effect():
    assert T.irab_effect_term("كان", "", "كان الجو جميلًا")["ok"] is False
