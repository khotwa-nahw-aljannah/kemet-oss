from kemet_ext import speech_review as S

BANK = [{"term": "الضحى", "pronunciation": "الضَّحى بضاد مفخمة"},
        {"term": "الظن", "pronunciation": ""}]


def test_no_confusion_when_the_reading_matches():
    assert S.detect_confusion("الصاد", "الصاد")["confusions"] == []


def test_a_confused_pair_is_detected():
    out = S.detect_confusion("الصبر", "السبر")
    assert out["ok"] is False and out["confusions"]


def test_a_non_confusable_difference_is_reported_as_such():
    out = S.detect_confusion("الوضوء", "الصلاة")
    assert out["ok"] is True and "مش من الحروف المتقاربة" in out["verdict"]


def test_confusion_needs_both_texts():
    assert S.detect_confusion("", "السبر")["ok"] is False


def test_clarity_averages_the_letters():
    out = S.articulation_clarity([{"letter": "س", "clarity": 0.8},
                                  {"letter": "ص", "clarity": 0.4}])
    assert out["average"] == 0.6 and out["weak"][0]["letter"] == "ص"


def test_all_clear_letters_are_reported():
    out = S.articulation_clarity([{"letter": "س", "clarity": 0.9}])
    assert out["weak"] == [] and "كل الحروف واضحة" in out["verdict"]


def test_clarity_needs_letters():
    assert S.articulation_clarity([])["ok"] is False


def test_missing_short_vowels_are_caught():
    out = S.short_vowels("كَتَبَ", "كتب")
    assert out["ok"] is False and "مفيش حركات" in out["verdict"]


def test_matching_vowels_pass():
    out = S.short_vowels("كَتَبَ", "كَتَبَ")
    assert out["ok"] is True


def test_an_undiacritized_target_cannot_be_compared():
    assert S.short_vowels("كتب", "كَتَبَ")["ok"] is False


def test_a_changed_word_ending_is_flagged():
    out = S.word_endings("جاء القاضي", "جاء القاضو")
    assert out["ok"] is False and out["endings"][0]["expected"] == "القاضي"


def test_matching_endings_pass():
    assert S.word_endings("جاء القاضي", "جاء القاضي")["ok"] is True


def test_endings_need_both_texts():
    assert S.word_endings("", "نص")["ok"] is False


def test_a_dropped_letter_is_caught():
    out = S.dropped_letters("الوضوء", "الوضو")
    assert out["ok"] is False and "ء" in out["missing"]


def test_no_dropped_letters_passes():
    assert S.dropped_letters("الوضوء", "الوضوء")["ok"] is True


def test_dropped_letters_need_both_texts():
    assert S.dropped_letters("", "نص")["ok"] is False


def test_a_short_madd_is_caught():
    out = S.madd_check("قال", "قل")
    assert out["ok"] is False and out["expected"] == 1


def test_a_correct_madd_passes():
    assert S.madd_check("قال", "قال")["ok"] is True


def test_a_target_without_madd_cannot_be_measured():
    assert S.madd_check("كتب", "كتب")["ok"] is False


def test_a_stored_pronunciation_is_returned():
    out = S.pronunciation_entry("الضحى", BANK)
    assert out["ok"] is True and "ضاد" in out["pronunciation"]


def test_a_term_without_a_stored_pronunciation_is_blocked():
    out = S.pronunciation_entry("الظن", BANK)
    assert out["ok"] is False and out["blocked"] is True


def test_an_unknown_term_is_blocked():
    assert S.pronunciation_entry("الكلمة", BANK)["blocked"] is True


def test_the_ed_ending_after_t_is_id():
    assert S.english_ending("wanted")["sound"] == "/ɪd/"


def test_the_ed_ending_after_k_is_t():
    assert S.english_ending("looked")["sound"] == "/t/"


def test_the_ed_ending_after_a_voiced_sound_is_d():
    assert S.english_ending("played")["sound"] == "/d/"


def test_the_s_ending_after_s_is_iz():
    assert S.english_ending("buses")["sound"] == "/ɪz/"


def test_the_s_ending_after_p_is_s():
    assert S.english_ending("cups")["sound"] == "/s/"


def test_the_s_ending_after_a_vowel_is_z():
    assert S.english_ending("dogs")["sound"] == "/z/"


def test_a_word_without_those_endings_is_refused():
    assert S.english_ending("book")["ok"] is False


def test_v_and_f_are_explained():
    out = S.english_confusable("van", "fan")
    assert out["ok"] is True and out["pairs"] == [("v", "f")]


def test_identical_english_words_are_refused():
    assert S.english_confusable("van", "van")["ok"] is False


def test_no_confusable_pair_is_reported():
    assert S.english_confusable("cat", "dog")["pairs"] == []


def test_a_spoken_answer_covering_all_points_passes():
    out = S.spoken_response("الوضوء شرط لصحة الصلاة", ["الوضوء", "شرط"])
    assert out["ok"] is True and out["score"] == 100.0


def test_a_partial_spoken_answer_names_the_missing_point():
    out = S.spoken_response("الوضوء شرط", ["الوضوء", "الدليل"])
    assert out["ok"] is False and out["missing"] == ["الدليل"]


def test_a_spoken_answer_needs_speech():
    assert S.spoken_response("", ["نقطة"])["ok"] is False


def test_a_spoken_answer_needs_key_points():
    assert S.spoken_response("كلام", [])["ok"] is False


def test_the_first_difference_is_located():
    out = S.locate_error("الوضوء شرط لصحة الصلاة", "الوضوء سنة لصحة الصلاة")
    assert out["position"] == 2 and out["heard"] == "سنة"


def test_identical_texts_have_no_error_position():
    assert S.locate_error("نص", "نص")["position"] is None


def test_extra_words_are_located():
    out = S.locate_error("الحكم جائز", "الحكم جائز جدًا")
    assert out["position"] == 3


def test_locating_needs_both_texts():
    assert S.locate_error("", "نص")["ok"] is False


def test_a_short_recording_is_invalid():
    out = S.recording_validity({"seconds": 0.2})
    assert out["valid"] is False and "قصير" in out["problems"][0]


def test_a_noisy_recording_is_invalid():
    out = S.recording_validity({"seconds": 5, "noise": 0.8})
    assert out["valid"] is False


def test_a_recording_without_speech_is_invalid():
    out = S.recording_validity({"seconds": 5, "speech_detected": False})
    assert out["valid"] is False


def test_a_good_recording_is_valid():
    assert S.recording_validity({"seconds": 5, "noise": 0.1})["valid"] is True


def test_no_recording_meta_fails():
    assert S.recording_validity({})["ok"] is False


def test_high_confidence_is_clearly_understandable():
    out = S.intelligibility([0.95, 0.9])
    assert out["band"] == "مفهوم بوضوح"


def test_medium_confidence_notes_unclear_words():
    out = S.intelligibility([0.9, 0.6])
    assert "بعض الكلمات" in out["band"] and out["unclear_positions"] == []


def test_low_confidence_needs_a_redo():
    out = S.intelligibility([0.4, 0.3])
    assert "صعب الفهم" in out["band"] and out["unclear_positions"] == [1, 2]


def test_intelligibility_needs_confidence_values():
    assert S.intelligibility([])["ok"] is False


def test_a_matching_transcript_passes():
    out = S.audio_text_match("الوضوء شرط", "الوضوء شرط")
    assert out["ok"] is True and out["ratio"] == 1.0


def test_a_diverging_transcript_fails():
    out = S.audio_text_match("الوضوء شرط لصحة الصلاة", "الوضوء سنة")
    assert out["ok"] is False and out["ratio"] < 0.8


def test_audio_matching_needs_both_texts():
    assert S.audio_text_match("", "نص")["ok"] is False
