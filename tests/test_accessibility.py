from kemet_ext import accessibility as A


def test_blocks_are_read_in_a_logical_order():
    out = A.reading_order([{"kind": "إجابة"}, {"kind": "عنوان"}, {"kind": "شاهد"}])
    assert out["order"] == ["عنوان", "شاهد", "إجابة"]


def test_the_whole_reading_chain_is_ordered():
    out = A.reading_order([{"kind": "إجابة"}, {"kind": "شاهد"}, {"kind": "شرح"},
                           {"kind": "فرع"}, {"kind": "عنوان"}, {"kind": "سؤال"}])
    assert out["order"] == ["عنوان", "فرع", "شرح", "شاهد", "سؤال", "إجابة"]


def test_an_unknown_block_kind_is_refused():
    assert A.reading_order([{"kind": "شيء"}])["ok"] is False


def test_no_blocks_fails():
    assert A.reading_order([])["ok"] is False


def test_a_clear_button_label_passes():
    assert A.label_buttons([{"label": "ابدأ المراجعة"}])["ok"] is True


def test_an_emoji_only_button_is_fixed():
    out = A.label_buttons([{"label": "✅", "action": "صح"}])
    assert out["ok"] is False and out["vague"] == ["✅"]


def test_a_button_without_a_label_is_fixed():
    out = A.label_buttons([{"action": "إعادة"}])
    assert out["ok"] is False and "اضغط للتنفيذ" in out["labels"][0]["label"]


def test_no_buttons_fails():
    assert A.label_buttons([])["ok"] is False


def test_an_existing_alt_text_is_kept():
    out = A.describe_image({"alt": "صفحة ٢٠ من الكتاب"})
    assert out["generated"] is False and out["alt"] == "صفحة ٢٠ من الكتاب"


def test_a_generated_description_names_the_content():
    out = A.describe_image({"kind": "صفحة", "detected": "مسألة إعراب"})
    assert out["generated"] is True and "مسألة إعراب" in out["alt"]


def test_no_description_without_detected_content():
    assert A.describe_image({"kind": "صفحة"})["ok"] is False


def test_no_image_fails():
    assert A.describe_image({})["ok"] is False


def test_a_verse_gets_start_and_end_cues():
    out = A.separator_cue("آية")
    assert out["start"] == "بداية الآية" and out["end"] == "نهاية الآية"


def test_a_hadith_gets_its_cues():
    assert A.separator_cue("حديث")["start"] == "بداية الحديث"


def test_an_unknown_cue_kind_is_refused():
    assert A.separator_cue("رابط")["ok"] is False


def test_a_table_becomes_spoken_lines():
    out = A.table_to_list([{"cells": ["الباب", "الدرس"]}, {"cells": ["العبادات", "الوضوء"]}])
    assert out["count"] == 1 and "الباب: العبادات" in out["lines"][0]


def test_a_table_without_headers_is_refused():
    assert A.table_to_list([{"cells": ["أ", "ب"]}])["ok"] is False


def test_no_table_fails():
    assert A.table_to_list([])["ok"] is False


def test_options_are_numbered():
    out = A.number_options(["جائز", "غير جائز"])
    assert out["options"] == ["1) جائز", "2) غير جائز"]


def test_duplicate_options_are_flagged():
    out = A.number_options(["جائز", "جائز"])
    assert out["ok"] is False and out["similar"] == [(1, 2)]


def test_no_options_fails():
    assert A.number_options([])["ok"] is False


def test_a_student_image_is_described_before_solving():
    out = A.describe_student_image({"kind": "صورة واجب", "subject": "نحو", "question_count": 3})
    assert out["ok"] is True and "3 سؤال" in out["description"]


def test_an_empty_image_description_is_refused():
    assert A.describe_student_image({})["ok"] is False


def test_image_meta_without_content_cannot_be_described():
    assert A.describe_student_image({"unknown": 1})["ok"] is False


def test_similar_letters_are_explained():
    out = A.distinguish_similar("الصاد", "السين")
    assert out["ok"] is True and "صاد مش سين" in out["difference"] or "سين مش صاد" in out["difference"]


def test_identical_words_have_no_difference():
    assert A.distinguish_similar("وضوء", "وضوء")["ok"] is False


def test_two_words_are_required():
    assert A.distinguish_similar("", "وضوء")["ok"] is False


def test_a_long_reply_is_split_for_listening():
    body = " ".join(["كلمة"] * 60) + "."
    out = A.split_long(body, 20)
    assert out["count"] >= 3


def test_a_short_reply_stays_one_chunk():
    assert A.split_long("الحكم جائز.", 20)["count"] == 1


def test_splitting_needs_text():
    assert A.split_long("")["ok"] is False


def test_the_answer_moves_to_the_front():
    out = A.locate_answer("شرح طويل. الحكم جائز. تفصيل.", "الحكم جائز")
    assert out["ok"] is True and out["text"].startswith("الإجابة:")


def test_an_answer_not_in_the_text_is_refused():
    assert A.locate_answer("نص", "إجابة مختلفة")["ok"] is False


def test_locating_needs_both_parts():
    assert A.locate_answer("", "إجابة")["ok"] is False


def test_a_repeated_intro_is_stripped():
    out = A.strip_repeated_intro("أهلاً بك\nأهلاً بك\nالحكم جائز")
    assert out["removed"] == 2 and out["text"] == "الحكم جائز"


def test_an_explicit_intro_is_stripped():
    out = A.strip_repeated_intro("تم. تم. الحكم جائز", "تم.")
    assert out["text"] == "الحكم جائز"


def test_no_intro_means_nothing_removed():
    out = A.strip_repeated_intro("الحكم جائز")
    assert out["removed"] == 0


def test_stripping_needs_text():
    assert A.strip_repeated_intro("")["ok"] is False


def test_long_sentences_are_shortened():
    body = " ".join(["كلمة"] * 30) + "."
    out = A.shorten_sentences(body, 10)
    assert out["count"] >= 3


def test_short_sentences_are_left_alone():
    out = A.shorten_sentences("الحكم جائز. والشرط معلوم.", 12)
    assert out["count"] == 2


def test_shortening_needs_text():
    assert A.shorten_sentences("")["ok"] is False


def test_two_similar_letters_in_one_sentence_are_flagged():
    out = A.separate_similar_words("كتب الصاد والسين في سطر واحد")
    assert out["ok"] is False and out["hits"]


def test_a_clean_sentence_passes():
    assert A.separate_similar_words("الحكم جائز بشرط بيان الأجل")["ok"] is True


def test_separation_needs_text():
    assert A.separate_similar_words("")["ok"] is False


def test_keywords_are_marked_in_the_stem():
    out = A.highlight_keywords("اذكر شروط الوضوء وفرائضه", ["شروط", "فرائضه"])
    assert out["ok"] is True and "**شروط**" in out["text"]


def test_a_keyword_not_in_the_stem_is_reported():
    out = A.highlight_keywords("اذكر شروط الوضوء", ["الدليل"])
    assert out["ok"] is False


def test_highlighting_needs_a_stem():
    assert A.highlight_keywords("", ["شروط"])["ok"] is False


def test_highlighting_needs_keywords():
    assert A.highlight_keywords("سؤال", [])["ok"] is False
