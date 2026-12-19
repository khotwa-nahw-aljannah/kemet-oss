from kemet_ext import transcript_quality as T

BANK = [{"term": "الوضوء", "definition": "استعمال ماء طهور في أعضاء مخصوصة"}]


def test_a_clear_question_passes():
    out = T.clear_spoken_question("اشرح لي شروط الوضوء", has_subject=True, has_demand=True)
    assert out["ok"] is True and out["need_clarify"] is False


def test_a_too_short_question_asks_for_clarification():
    out = T.clear_spoken_question("وضوء")
    assert out["ok"] is False and out["need_clarify"] is True


def test_a_missing_subject_is_named():
    out = T.clear_spoken_question("اشرح لي الشروط كاملة", has_subject=False, has_demand=True)
    assert out["missing"] == ["المادة"]


def test_an_empty_question_is_refused():
    assert T.clear_spoken_question("")["ok"] is False


def test_a_truncated_start_is_detected():
    out = T.truncated_start({"lead_silence": 0.0, "first_energy": 0.9})
    assert out["truncated"] is True


def test_a_normal_start_passes():
    assert T.truncated_start({"lead_silence": 0.3, "first_energy": 0.9})["truncated"] is False


def test_truncation_needs_audio_meta():
    assert T.truncated_start({})["ok"] is False


def test_a_long_pause_ends_the_speech():
    out = T.speech_silence_boundary([{"kind": "speech", "seconds": 2}, {"kind": "silence", "seconds": 1}])
    assert out["ended"] is True


def test_a_short_pause_does_not_end_the_speech():
    out = T.speech_silence_boundary([{"kind": "silence", "seconds": 0.3}])
    assert out["ended"] is False


def test_no_audio_events_fail():
    assert T.speech_silence_boundary([])["ok"] is False


def test_an_accurate_transcript_passes():
    out = T.word_accuracy("الوضوء شرط لصحة الصلاة", "الوضوء شرط لصحة الصلاة")
    assert out["ok"] is True and out["wer"] == 0.0


def test_a_sloppy_transcript_fails():
    out = T.word_accuracy("الوضوء شرط لصحة الصلاة", "الوضو شرط")
    assert out["ok"] is False and out["wer"] > 0.15


def test_accuracy_needs_a_reference():
    assert T.word_accuracy("", "نص")["ok"] is False


def test_matching_providers_agree():
    out = T.provider_disagreement({"a": "الوضوء شرط", "b": "الوضوء شرط"})
    assert out["agree"] is True


def test_disagreeing_providers_need_confirmation():
    out = T.provider_disagreement({"a": "الوضوء شرط", "b": "الوصول شرط"})
    assert out["ok"] is False and out["agree"] is False


def test_one_provider_is_not_a_comparison():
    assert T.provider_disagreement({"a": "نص"})["ok"] is False


def test_low_confidence_words_are_flagged():
    out = T.low_confidence_words(["الوضوء", "شرط"], [0.9, 0.4])
    assert out["ok"] is False and out["weak"][0]["word"] == "شرط"


def test_confident_words_pass():
    assert T.low_confidence_words(["الوضوء"], [0.95])["ok"] is True


def test_mismatched_lists_are_refused():
    assert T.low_confidence_words(["أ", "ب"], [0.9])["ok"] is False


def test_listen_and_repeat_scores_well():
    out = T.listen_repeat([{"correct": True}, {"correct": True}])
    assert out["score"] == 100.0 and out["ok"] is True


def test_improvement_is_detected():
    out = T.listen_repeat([{"correct": False}, {"correct": True}])
    assert out["improved"] is True


def test_listen_and_repeat_needs_attempts():
    assert T.listen_repeat([])["ok"] is False


def test_a_good_audio_sample_passes_the_gate():
    assert T.audio_quality_gate({"seconds": 3, "noise": 0.1})["send"] is True


def test_a_noisy_sample_is_blocked():
    out = T.audio_quality_gate({"seconds": 3, "noise": 0.8})
    assert out["send"] is False and "ضجيج عالي" in out["problems"]


def test_a_clipped_sample_is_blocked():
    out = T.audio_quality_gate({"seconds": 3, "noise": 0.1, "clipping": 0.4})
    assert out["send"] is False


def test_the_gate_needs_audio_meta():
    assert T.audio_quality_gate({})["ok"] is False


def test_contiguous_chunks_pass():
    out = T.continuity_check([{"id": 1, "start": 0, "end": 5}, {"id": 2, "start": 5, "end": 9}])
    assert out["ok"] is True


def test_a_gap_in_the_recording_is_caught():
    out = T.continuity_check([{"id": 1, "start": 0, "end": 5}, {"id": 2, "start": 7, "end": 9}])
    assert out["ok"] is False and out["gaps"][0]["gap"] == 2.0


def test_continuity_needs_chunks():
    assert T.continuity_check([])["ok"] is False


def test_a_complete_chart_description_passes():
    out = T.describe_chart_aloud("الرسم فيه محور أفقي ومحور رأسي ونقطة عالية",
                                 ["محور أفقي", "محور رأسي", "نقطة عالية"])
    assert out["ok"] is True


def test_a_missing_chart_element_is_named():
    out = T.describe_chart_aloud("الرسم فيه محور أفقي", ["محور أفقي", "نقطة عالية"])
    assert out["missing"] == ["نقطة عالية"]


def test_chart_description_needs_elements():
    assert T.describe_chart_aloud("وصف", [])["ok"] is False


def test_an_effect_with_causes_passes():
    out = T.causal_explanation("ضعف الدرجة", ["قلة المراجعة"])
    assert out["ok"] is True and len(out["causes"]) == 1


def test_an_effect_without_causes_is_refused():
    assert T.causal_explanation("ضعف الدرجة", [])["ok"] is False


def test_a_matching_example_passes():
    assert T.example_fit("الفرض", "الصلاة المفروضة", matches=True)["ok"] is True


def test_a_mismatched_example_is_refused():
    assert T.example_fit("الفرض", "صلاة السنة", matches=False)["ok"] is False


def test_an_example_needs_both_parts():
    assert T.example_fit("الفرض", "", matches=True)["ok"] is False


def test_self_correction_is_detected():
    out = T.self_correction("الحكم جائز، أقصد واجب")
    assert out["corrected"] is True and "أقصد" in out["markers"]


def test_no_self_correction_is_reported():
    assert T.self_correction("الحكم جائز")["corrected"] is False


def test_self_correction_needs_speech():
    assert T.self_correction("")["ok"] is False


def test_an_answer_that_meets_the_demand_passes():
    out = T.read_question_first("اذكر الشروط", "الشروط هي النية والترتيب", ["النية", "الترتيب"])
    assert out["ok"] is True


def test_an_answer_missing_the_demand_is_flagged():
    out = T.read_question_first("اذكر الشروط", "النية", ["النية", "الترتيب"])
    assert out["missing"] == ["الترتيب"]


def test_reading_the_question_needs_a_demand():
    assert T.read_question_first("سؤال", "جواب", [])["ok"] is False


def test_a_colloquial_explanation_keeps_the_term():
    out = T.colloquial_explanation("الوضوء", "الوضوء يعني تغسل وشك وإيديك")
    assert out["ok"] is True


def test_a_colloquial_explanation_that_drops_the_term_is_flagged():
    out = T.colloquial_explanation("الوضوء", "يعني تغسل وشك")
    assert out["ok"] is False


def test_a_colloquial_explanation_needs_a_term():
    assert T.colloquial_explanation("", "كلام")["ok"] is False


def test_speech_becomes_review_points():
    out = T.speech_to_points("الوضوء شرط. النية ركن. الترتيب واجب.", 2)
    assert out["count"] == 2


def test_speech_to_points_needs_speech():
    assert T.speech_to_points("")["ok"] is False


def test_explaining_without_the_book_covers_the_points():
    out = T.explain_without_book("الوضوء شرط والنية ركن", ["الوضوء", "النية"])
    assert out["ok"] is True


def test_a_missing_point_in_the_explanation_is_named():
    out = T.explain_without_book("الوضوء شرط", ["الوضوء", "النية"])
    assert out["missing"] == ["النية"]


def test_explaining_without_the_book_needs_points():
    assert T.explain_without_book("كلام", [])["ok"] is False


def test_a_known_term_can_be_explained():
    out = T.term_clarity("الوضوء", BANK)
    assert out["ok"] is True and out["definition"]


def test_an_unknown_term_is_blocked():
    out = T.term_clarity("التيمم", BANK)
    assert out["ok"] is False and out["blocked"] is True


def test_a_term_is_required():
    assert T.term_clarity("", BANK)["ok"] is False


def test_feedback_shows_improvement():
    out = T.improvement_after_feedback(0.5, 0.8)
    assert out["verdict"].startswith("بعد التوجيه: تحسن")


def test_feedback_can_show_no_change():
    assert "مفيش تغير" in T.improvement_after_feedback(0.7, 0.71)["verdict"]


def test_invalid_scores_are_refused():
    assert T.improvement_after_feedback(1.5, 0.8)["ok"] is False


def test_a_short_recording_cannot_be_assessed():
    out = T.assessment_quality({"seconds": 1})
    assert out["issue_assessment"] is False and "قصير" in out["reasons"][0]


def test_low_transcript_confidence_blocks_the_assessment():
    out = T.assessment_quality({"seconds": 5, "transcript_confidence": 0.4})
    assert out["issue_assessment"] is False


def test_a_good_recording_can_be_assessed():
    out = T.assessment_quality({"seconds": 5, "transcript_confidence": 0.9, "noise": 0.1})
    assert out["issue_assessment"] is True


def test_assessment_quality_needs_meta():
    assert T.assessment_quality({})["ok"] is False
