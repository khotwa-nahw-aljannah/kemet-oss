from kemet_ext import oral_training as O


def test_a_noisy_recording_is_not_a_pronunciation_problem():
    out = O.distinguish_noise({"noise": 0.8, "clarity": 0.4})
    assert out["cause"] == "التسجيل"


def test_a_clear_recording_with_weak_clarity_is_a_pronunciation_problem():
    out = O.distinguish_noise({"noise": 0.1, "clarity": 0.3})
    assert out["cause"] == "النطق"


def test_a_clean_recording_has_no_problem():
    assert O.distinguish_noise({"noise": 0.1, "clarity": 0.9})["cause"] is None


def test_noise_analysis_needs_meta():
    assert O.distinguish_noise({})["ok"] is False


def test_an_explanation_covering_all_points_passes():
    out = O.explain_aloud_check("الوضوء شرط لصحة الصلاة", ["الوضوء", "شرط"])
    assert out["ok"] is True and out["score"] == 100.0


def test_a_partial_explanation_names_the_missing_point():
    out = O.explain_aloud_check("الوضوء شرط", ["الوضوء", "الدليل"])
    assert out["missing"] == ["الدليل"]


def test_an_explanation_needs_speech():
    assert O.explain_aloud_check("", ["نقطة"])["ok"] is False


def test_a_structured_answer_in_order_passes():
    out = O.structured_answer_check("الحكم: جائز. الدليل: من السنة. التعليل: رفع الحرج.")
    assert out["ok"] is True and out["present"] == ["الحكم", "الدليل", "التعليل"]


def test_a_missing_element_is_named():
    out = O.structured_answer_check("الحكم: جائز. التعليل: رفع الحرج.")
    assert out["ok"] is False and out["missing"] == ["الدليل"]


def test_a_wrong_order_is_flagged():
    out = O.structured_answer_check("الدليل: من السنة. الحكم: جائز. التعليل: رفع الحرج.")
    assert out["ok"] is False and "الترتيب" in out["verdict"]


def test_an_unstructured_answer_is_refused():
    out = O.structured_answer_check("جائز لأنه أهون")
    assert out["ok"] is False and len(out["missing"]) == 3


def test_a_sudden_question_is_linked_to_prepared_material():
    out = O.sudden_question("وإيه دليل الوضوء؟", ["دليل الوضوء"])
    assert out["strategy"] == "ربط بالسؤال المحضَّر"


def test_an_unrelated_sudden_question_gets_a_general_strategy():
    out = O.sudden_question("سؤال جديد تمامًا", ["الوضوء"])
    assert len(out["steps"]) == 3


def test_a_sudden_question_needs_text():
    assert O.sudden_question("", [])["ok"] is False


def test_reciting_accurately_passes():
    out = O.recite_from_memory("الحمد لله رب العالمين", "الحمد لله رب العالمين")
    assert out["ok"] is True and out["accuracy"] == 1.0


def test_a_partial_recitation_is_reported():
    out = O.recite_from_memory("الحمد لله رب العالمين الرحمن الرحيم", "الحمد لله رب")
    assert out["ok"] is False and out["coverage"] < 1


def test_recitation_needs_both_texts():
    assert O.recite_from_memory("", "نص")["ok"] is False


def test_a_complete_oral_summary_passes():
    out = O.oral_summary_check("الوضوء شرط والصلاة تحتاج طهارة", ["الوضوء", "الصلاة"])
    assert out["ok"] is True


def test_a_missing_idea_is_named():
    out = O.oral_summary_check("الوضوء شرط", ["الوضوء", "الصلاة"])
    assert out["missing"] == ["الصلاة"]


def test_an_oral_summary_needs_ideas():
    assert O.oral_summary_check("كلام", [])["ok"] is False


def test_pronunciation_improvement_is_measured():
    out = O.pronunciation_trend([{"score": 0.5}, {"score": 0.7}])
    assert out["trend"] == "تحسن" and out["diff"] == 0.2


def test_pronunciation_regression_is_measured():
    assert O.pronunciation_trend([{"score": 0.8}, {"score": 0.6}])["trend"] == "تراجع"


def test_stable_pronunciation_is_measured():
    assert O.pronunciation_trend([{"score": 0.7}, {"score": 0.71}])["trend"] == "ثبات"


def test_a_trend_needs_two_measurements():
    assert O.pronunciation_trend([{"score": 0.5}])["ok"] is False


def test_a_pause_ends_the_question():
    out = O.end_of_question([{"kind": "speech", "seconds": 2}, {"kind": "silence", "seconds": 1}])
    assert out["ended"] is True


def test_speech_after_silence_restarts_the_wait():
    out = O.end_of_question([{"kind": "silence", "seconds": 1}, {"kind": "speech", "seconds": 2}])
    assert out["ended"] is False


def test_a_short_pause_is_not_an_end():
    out = O.end_of_question([{"kind": "silence", "seconds": 0.3}])
    assert out["ended"] is False


def test_no_audio_events_fails():
    assert O.end_of_question([])["ok"] is False


def test_two_candidates_need_confirmation():
    out = O.ambiguous_words(["الوضوء", "الوصول"])
    assert out["needs_confirmation"] is True and len(out["options"]) == 2


def test_one_candidate_is_clear():
    out = O.ambiguous_words(["الوضوء"])
    assert out["needs_confirmation"] is False


def test_ambiguity_needs_candidates():
    assert O.ambiguous_words([])["ok"] is False


def test_arabic_only_is_detected():
    assert O.detect_language("ما حكم الوضوء")["lang"] == "عربي"


def test_english_only_is_detected():
    assert O.detect_language("what is the ruling")["lang"] == "إنجليزي"


def test_a_mixed_request_is_detected():
    assert O.detect_language("اشرح لي the rule of wudu please")["lang"] == "مختلط"


def test_language_detection_needs_text():
    assert O.detect_language("")["ok"] is False


def test_repeated_pronunciation_errors_are_tracked():
    out = O.pronunciation_memory([{"errors": ["ضاد"]}, {"errors": ["ضاد"]}, {"errors": ["سين"]}])
    assert out["top"] == "ضاد" and out["repeated"] == {"ضاد": 2}


def test_no_pronunciation_history_fails():
    assert O.pronunciation_memory([])["ok"] is False


def test_a_hard_word_gets_a_drill():
    out = O.hard_word_drill("الضحى", [{"correct": False}, {"correct": False}])
    assert out["drill"] is True and len(out["steps"]) == 3


def test_a_correct_word_needs_no_drill():
    out = O.hard_word_drill("الضحى", [{"correct": True}])
    assert out["drill"] is False


def test_a_drill_needs_attempts():
    assert O.hard_word_drill("الضحى", [])["ok"] is False


def test_a_drill_needs_a_word():
    assert O.hard_word_drill("", [{"correct": False}])["ok"] is False


def test_high_confidence_is_trusted():
    out = O.transcript_confidence(0.95)
    assert out["band"] == "عالية" and out["confirm"] is False


def test_low_confidence_needs_confirmation():
    out = O.transcript_confidence(0.5)
    assert out["band"] == "منخفضة" and out["confirm"] is True


def test_an_invalid_confidence_is_refused():
    assert O.transcript_confidence(1.5)["ok"] is False


def test_listening_discrimination_above_eighty_passes():
    out = O.listening_discrimination([{"expected": "س", "heard": "س"},
                                      {"expected": "ص", "heard": "ص"}])
    assert out["score"] == 100.0 and out["ok"] is True


def test_listening_discrimination_below_eighty_fails():
    out = O.listening_discrimination([{"expected": "س", "heard": "ص"},
                                      {"expected": "ص", "heard": "ص"}])
    assert out["ok"] is False and out["score"] == 50.0


def test_listening_discrimination_needs_attempts():
    assert O.listening_discrimination([])["ok"] is False
