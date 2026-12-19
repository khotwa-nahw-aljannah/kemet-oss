from kemet_ext import wording_variants as w


def test_the_same_word_with_the_wrong_vowel_is_a_vowel_error():
    out = w.classify_error("عَلَمَ", "عَلِمَ")
    assert out["kind"] == "ضبط" and "الخصم على الضبط بس" in out["verdict"]


def test_a_different_word_is_a_word_error():
    assert w.classify_error("كتب", "علم")["kind"] == "كلمة"


def test_an_identical_answer_is_marked_correct():
    assert w.classify_error("علم", "علم")["ok"] is True


def test_a_hamza_difference_is_an_accepted_spelling():
    out = w.accepted_spelling("ان شاء الله", "إن شاء الله")
    assert out["accepted"] is True and out["how"] == "رسم مكافئ"


def test_a_listed_variant_is_accepted():
    out = w.accepted_spelling("إبن", "ابن", variants=["إبن"])
    assert out["accepted"] is True and out["how"] == "وجه معتمد"


def test_a_really_different_word_is_not_a_spelling_variant():
    assert w.accepted_spelling("قلم", "علم")["accepted"] is False


def test_a_punctuation_change_that_splits_the_meaning_is_flagged():
    out = w.punctuation_effect("الواجب. السنة", "الواجب والسنة")
    assert out["kind"] == "كلمات"


def test_losing_a_sentence_break_changes_the_meaning():
    out = w.punctuation_effect("أولاً. ثانياً", "أولاً ثانياً")
    assert out["changed"] is True and out["kind"] == "معنى"


def test_a_comma_difference_is_only_formatting():
    out = w.punctuation_effect("الفاعل، مرفوع", "الفاعل مرفوع")
    assert out["changed"] is True and out["kind"] == "شكل"


def test_identical_punctuation_passes():
    assert w.punctuation_effect("الفاعل مرفوع.", "الفاعل مرفوع.")["changed"] is False


def test_an_accepted_name_for_the_term_is_known():
    out = w.term_variants("المبتدأ", ["المبتدأ"])
    assert out["known"] is True and out["canonical"] == "المبتدأ"


def test_a_collective_form_maps_to_the_canonical_term():
    out = w.term_variants("الطلاب", ["الطالب"])
    assert out["known"] is True and out["canonical"] == "الطالب"


def test_a_term_outside_the_chapter_is_refused():
    assert w.term_variants("التجويد", ["المبتدأ"])["known"] is False


def test_a_plural_is_accepted_for_its_singular():
    out = w.number_form_ok("الطلاب", "الطالب")
    assert out["ok"] is True and out["why"] == "مفرد/جمع"


def test_a_different_word_in_another_number_is_refused():
    assert w.number_form_ok("الكتب", "الطالب")["ok"] is False
