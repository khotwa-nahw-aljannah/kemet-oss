from kemet_ext import speech_drills as S


def test_hamza_check():
    assert S.hamza_check("أحمد", "أحمد")["pass"] is True
    out = S.hamza_check("أحمد", "احمد")
    assert out["pass"] is False and out["expected"] == "قطع" and out["heard"] == "وصل"
    assert S.hamza_check("بيت", "بيت")["ok"] is False


def test_scientific_term_syllables():
    out = S.scientific_term_syllables("كهرومغناطيسي", "كهرومغناطيسي", ["كهرو", "مغنا", "طيسي"])
    assert out["pass"] is True
    bad = S.scientific_term_syllables("كهرومغناطيسي", "كهرو", ["كهرو", "مغنا", "طيسي"])
    assert bad["pass"] is False and bad["syllables"]
    assert S.scientific_term_syllables("س", "س")["pass"] is True


def test_similar_sounding_pair():
    out = S.similar_sounding("ضل", "ظل")
    assert out["ok"] is True and "جملة" in out["drill"]
    assert S.similar_sounding("ضل", "ضل")["ok"] is False


def test_english_stress():
    assert S.english_stress("record", 1, 1)["pass"] is True
    assert S.english_stress("record", 2, 1)["pass"] is False
    assert S.english_stress("record", 2, 1, ["re", "cord"])["pass"] is False
    assert S.english_stress("record", 1, 5, ["re", "cord"])["ok"] is False


def test_linking_words():
    assert S.linking_words(["pick", "it", "up"], True)["pass"] is True
    assert S.linking_words(["pick", "it", "up"], False)["pass"] is False
    assert S.linking_words(["a"], True)["ok"] is False


def test_response_start():
    assert S.response_start(10.0, 11.0)["pass"] is True
    assert S.response_start(10.0, 12.0)["pass"] is True
    assert S.response_start(10.0, 20.0)["pass"] is False
    assert S.response_start(10.0, 5.0)["ok"] is False


def test_incomplete_sentence():
    assert S.incomplete_sentence("الطالب مجتهد.")["complete"] is True
    assert S.incomplete_sentence("الطالب")["complete"] is False
    assert S.incomplete_sentence("")["ok"] is False


def test_pause_placement():
    assert S.pause_placement([1.0, 2.0], [1.0, 2.0])["ok"] is True
    assert S.pause_placement([1.5], [1.0, 2.0])["ok"] is False
    assert S.pause_placement([], [])["ok"] is False


def test_number_pronunciation():
    assert S.number_pronunciation("١٢٣", "١٢٣")["pass"] is True
    assert S.number_pronunciation("١٢٣", "١٢٤")["pass"] is False
    assert S.number_pronunciation("١٢٣", "123")["pass"] is True


def test_foreign_terms():
    assert S.foreign_terms("Avicenna", "avicenna")["pass"] is True
    assert S.foreign_terms("Avicenna", "Africana")["pass"] is False


def test_auto_start_and_edit():
    assert S.auto_start_speech(800)["start"] is True
    assert S.auto_start_speech(3000)["start"] is False
    assert S.auto_start_speech(-1)["ok"] is False
    assert S.edit_before_send("أنا", "أنا فهمت")["edited"] is True
    assert S.edit_before_send("أنا", "أنا", allowed=False)["edited"] is False


def test_tone_stability():
    assert S.tone_stability([100, 105, 102])["pass"] is True
    assert S.tone_stability([50, 200, 60])["pass"] is False
    assert S.tone_stability([100])["ok"] is False


def test_letter_traits():
    assert S.letter_traits("ص", ["استعلاء", "همس"], ["همس"])["missing"] == ["استعلاء"]
    assert S.letter_traits("ص", ["همس"], ["همس"])["ok"] is True
    assert S.letter_traits("", ["همس"], [])["ok"] is False


def test_attempt_diff_and_context():
    assert S.attempt_diff("قلب", "قلب")["same"] is True
    assert S.attempt_diff("قلب", "كلب")["changed"] is True
    assert S.letter_context("ب", ["ق"], 0.9)["pass"] is True
    assert S.letter_context("ب", ["ق"], 0.4)["pass"] is False
    assert S.letter_context("ب", [], 2)["ok"] is False


def test_chemical_symbol():
    assert S.chemical_symbol_read("H2O", "H2O")["pass"] is True
    assert S.chemical_symbol_read("H2O", "HO")["pass"] is False


def test_one_minute_answer():
    assert S.one_minute_answer("جواب", 50)["pass"] is True
    assert S.one_minute_answer("جواب", 90)["pass"] is False
    assert S.one_minute_answer("", 50)["ok"] is False


def test_rephrase_and_independence():
    assert S.rephrase_not_repeat(["الفكرة كذا", "الفكرة كذا"])["ok"] is False
    assert S.rephrase_not_repeat(["الفكرة كذا", "يعني باختصار كذا"])["ok"] is True
    assert S.audio_independence(0)["pass"] is True
    assert S.audio_independence(3)["pass"] is False


def test_riwayah_and_historical_names():
    assert S.riwayah_pronunciation("نبأنا", "أنبأنا", ["أنبأنا", "نبأنا"])["ok"] is True
    assert S.riwayah_pronunciation("نبأنا", "حدثنا", ["أنبأنا"])["ok"] is False
    assert S.historical_names(["صلاح الدين"], ["صلاح الدين"])["ok"] is True
    assert S.historical_names(["صلاح الدين", "بيبرس"], ["صلاح الدين"])["missing"] == ["بيبرس"]


def test_volume_checks():
    assert S.whisper_clarity(-30)["pass"] is True
    assert S.whisper_clarity(-60)["pass"] is False
    assert S.signal_clip(-6)["pass"] is True
    assert S.signal_clip(-1)["pass"] is False
    assert S.low_level(-20)["pass"] is True
    assert S.low_level(-55)["pass"] is False


def test_multisyllable_tanween_shadda():
    assert S.multisyllable_order(["مس", "تشفى"], "مستشفى")["pass"] is True
    assert S.multisyllable_order(["مس", "تشفى"], "تشفىمس")["pass"] is False
    assert S.tanween_clarity("كتابًا", True)["pass"] is True
    assert S.tanween_clarity("كتابًا", False)["pass"] is False
    assert S.shadda_clarity("شدّ", True)["pass"] is True


def test_retention_and_instructions():
    assert S.pronunciation_retention([{"correct": True}])["pass"] is True
    assert S.pronunciation_retention([{"correct": False}])["pass"] is False
    assert S.pronunciation_retention([])["ok"] is False
    assert S.spoken_instructions("افتح الكتاب", ["افتح الكتاب"], ["افتح الكتاب", "اكتب"])["missing"] == ["اكتب"]


def test_split_and_noise():
    assert S.split_by_meaning([1.0], [1.0, 2.0])["ok"] is True
    assert S.split_by_meaning([1.5], [1.0, 2.0])["ok"] is False
    assert S.speech_over_music(20)["pass"] is True
    assert S.speech_over_music(5)["pass"] is False


def test_mic_and_speed_and_dialect():
    assert S.mic_choice({"device": "USB", "gain": 1})["pass"] is True
    out = S.mic_choice({"muted": True, "device": "افتراضي", "gain": 0.2})
    assert out["pass"] is False and len(out["problems"]) == 3
    assert S.mic_choice({})["ok"] is False
    assert S.speed_vs_clarity(120, 0.9)["pass"] is True
    assert S.speed_vs_clarity(220, 0.6)["pass"] is False
    assert S.dialect_level("شرح")["level"] == "عامي مبسّط"
    assert S.dialect_level("إجابة امتحان")["level"] == "فصحى"
    assert S.dialect_level("حاجة تانية")["ok"] is False
