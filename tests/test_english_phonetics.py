from kemet_ext import english_phonetics as P


def test_a_sound_is_described_by_tongue_and_lips_with_examples():
    out = P.sound_position("اللسان بين الأسنان", "شفتان مبتعدتان", ["think", "three"])
    assert out["examples"] == ["think", "three"] and out["tongue"]


def test_a_sound_description_needs_examples():
    assert P.sound_position("لسان", "شفتان", [])["ok"] is False


def test_a_sound_description_needs_the_articulators():
    assert P.sound_position("", "شفتان", ["a"])["ok"] is False


def test_a_minimal_pair_asks_which_word_was_heard_when_audio_exists():
    out = P.minimal_pair("ship", "sheep", True)
    assert out["ask_which_heard"] is True and out["pair"] == ["ship", "sheep"]


def test_without_audio_no_listening_question_is_asked():
    out = P.minimal_pair("ship", "sheep", False)
    assert out["ask_which_heard"] is False


def test_identical_words_are_not_a_minimal_pair():
    assert P.minimal_pair("ship", "ship")["ok"] is False


def test_word_stress_marks_the_syllable_and_asks_for_a_reread():
    out = P.word_stress("important", 1)
    assert out["mark"] == "ˈ" and out["read_again"] is True and out["stressed"] == 1


def test_a_stress_drill_needs_a_word():
    assert P.word_stress("")["ok"] is False


def test_spelling_and_sound_are_compared_across_words():
    out = P.spelling_vs_sound("a", ["cat", "car"])
    assert out["sound_varies"] is True and len(out["words"]) == 2


def test_spelling_comparison_needs_two_words():
    assert P.spelling_vs_sound("a", ["cat"])["ok"] is False


def test_clarity_is_kept_separate_from_speed():
    out = P.reading_clarity(True, 3, True)
    assert out["clarity_separate_from_speed"] is True and out["unrecognised"] == 3


def test_unrecognised_words_without_a_recording_are_refused():
    assert P.reading_clarity(False, 2)["ok"] is False


def test_a_bad_unrecognised_count_is_refused():
    assert P.reading_clarity(True, "كثير")["ok"] is False
