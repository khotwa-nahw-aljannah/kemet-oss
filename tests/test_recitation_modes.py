from kemet_ext import recitation_modes as R


def test_live_voice_falls_back_without_mic():
    out = R.live_voice_session(False, "النص")
    assert out["started"] is False and out["fallback"]


def test_live_voice_needs_reference():
    assert R.live_voice_session(True, "")["ok"] is False
    assert R.live_voice_session(True, "النص")["started"] is True


def test_blind_recitation_invalid_when_text_visible():
    out = R.blind_recitation(True, "النص")
    assert out["valid"] is False


def test_blind_recitation_valid_without_text():
    out = R.blind_recitation(False, "النص")
    assert out["valid"] is True


def test_first_word_hint_only_one_word():
    out = R.first_word_prompt("الحمد لله رب العالمين", 0)
    assert out["hint"] == "الحمد"
    assert R.first_word_prompt("نص", 9)["ok"] is False


def test_fill_verse_blanks_single_word():
    out = R.fill_verse("الحمد لله رب العالمين", 1)
    assert out["prompt"].count("____") == 1 and out["answer"] == "لله"


def test_mutual_recitation_needs_two_turns():
    assert R.mutual_recitation(["أحمد"])["complete"] is False
    assert R.mutual_recitation(["أحمد", "سارة"])["complete"] is True


def test_segment_recitation_splits_short():
    out = R.segment_recitation("كلمة " * 12, 5)
    assert out["count"] == 3
    assert all(len(s.split()) <= 5 for s in out["segments"])


def test_segment_recitation_validates_limit():
    assert R.segment_recitation("نص", 0)["ok"] is False
    assert R.segment_recitation("")["ok"] is False


def test_question_recitation_needs_questions():
    assert R.question_recitation([])["ok"] is False
    assert R.question_recitation(["ما أول المتن؟"])["ok"] is True


def test_review_due_after_interval():
    out = R.review_before_forgetting("2026-12-01", 7, "2026-12-14")
    assert out["due"] is True and out["elapsed"] == 13
    assert R.review_before_forgetting("2026-12-10", 7, "2026-12-14")["due"] is False


def test_review_rejects_bad_dates():
    assert R.review_before_forgetting("1/12", 7, "2026-12-14")["ok"] is False


def test_memorized_log_reports_shaky():
    out = R.memorized_log([{"title": "الجزء ١", "state": "ثابت"},
                           {"title": "الجزء ٢", "state": "متعثر"}])
    assert out["shaky"] == ["الجزء ٢"]
    assert R.memorized_log([{"title": "x", "state": "غريب"}])["ok"] is False


def test_offline_recitation_needs_saved_reference():
    assert R.offline_recitation(False, True)["works"] is False
    assert R.offline_recitation(True, True)["works"] is True


def test_recording_library_indexes():
    out = R.recording_library([{"subject": "القرآن", "topic": "الجزء ١",
                                "date": "2026-12-14"}])
    assert out["ok"] is True
    assert R.recording_library([{"subject": "القرآن"}])["ok"] is False


def test_next_step_repeats_same_segment_on_errors():
    out = R.next_step("متعثر", 4)
    assert "المقطع نفسه" in out["step"]
    assert R.next_step("ثابت")["step"].startswith("ربط")


def test_openings_test_scores_prefix():
    out = R.openings_test(["الحمد لله", "قل هو الله"], ["الحمد لله رب", "خطأ"])
    assert out["correct"] == 1
    assert R.openings_test(["الحمد"], ["أ", "ب"])["ok"] is False


def test_group_recitation_lists_waiting_students():
    out = R.group_recitation(["أحمد", "سارة", "علي"], ["دور أحمد"])
    assert out["complete"] is False and out["waiting"] == ["سارة", "علي"]


def test_stability_needs_delayed_recall():
    assert R.stability_test(True, False)["stable"] is False
    assert R.stability_test(True, True)["stable"] is True
    assert R.stability_test(True, True, 0)["ok"] is False
