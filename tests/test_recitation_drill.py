from kemet_ext import recitation_drill as m


# ---- 702
def test_a_meaning_cue_starts_the_recall():
    out = m.recall_prompt("البيت", "فكرة البيت")
    assert out["ok"] is True and out["hint_used"] is False


def test_a_cued_recall_is_logged_for_the_next_review():
    out = m.recall_prompt("البيت", "فكرة البيت", hint_used=True)
    assert out["log"]["needs_review"] is True and "تلميح" in out["verdict"]


def test_a_recall_without_a_cue_is_refused():
    assert m.recall_prompt("البيت", "")["ok"] is False


# ---- 703
def test_similar_words_in_the_passage_are_found():
    out = m.similar_words("عَلِمَ عَلَمَ")
    assert out["pairs"] and "الضبط" in out["verdict"]


def test_plain_text_has_no_similar_pairs():
    assert m.similar_words("الحمد لله")["pairs"] == {}


def test_the_right_letters_with_the_wrong_vowel_are_flagged_separately():
    out = m.check_placement("عَلِمَ", "عَلِمَ", "عَلَمَ")
    assert out["ok"] is False and "الضبط غلط" in out["verdict"]


def test_a_correct_placement_passes():
    assert m.check_placement("عَلِمَ", "عَلِمَ", "عَلِمَ")["ok"] is True


def test_different_letters_are_not_a_vowel_issue():
    out = m.check_placement("عَلِمَ", "عَلِمَ", "كَتَبَ")
    assert out["ok"] is False and "الحروف نفسها مختلفة" in out["verdict"]


# ---- 704
def test_the_timer_counts_speech_and_pauses():
    out = m.recitation_timer([{"seconds": 60, "pause": 5}])
    assert out["total"] == 65.0 and out["pauses"] == 5.0


def test_the_timer_compares_with_the_previous_run():
    out = m.recitation_timer([{"seconds": 60, "pause": 5}], previous_seconds=70)
    assert out["delta"] == -5.0 and "أسرع" in out["verdict"]


def test_a_slower_run_is_stated_plainly():
    out = m.recitation_timer([{"seconds": 80}], previous_seconds=70)
    assert out["delta"] == 10.0 and "أبطأ" in out["verdict"]


# ---- 707
def test_the_recording_stays_on_the_device():
    out = m.record_attempt({"id": "r1"}, local_only=True)
    assert out["saved"] is True and out["local_only"] is True


def test_uploading_the_recording_is_refused():
    out = m.record_attempt({"id": "r1"}, local_only=False)
    assert out["saved"] is False and "مش بيترفع" in out["verdict"]


def test_error_marks_are_ordered_by_time():
    recording = m.mark_error_time({"marks": []}, 30, "ثاني")
    out = m.mark_error_time({"marks": recording["marks"]}, 10, "أول")
    assert [x["at"] for x in out["marks"]] == [10.0, 30.0]


# ---- 709
def test_a_stop_that_breaks_the_meaning_is_caught():
    out = m.waqf_check("الحمد لله رب العالمين", "الحمد لله", [12])
    assert out["ok"] is False and "بيقطع المعنى" in out["verdict"]


def test_a_complete_stop_passes():
    out = m.waqf_check("الحمد لله رب العالمين", "رب العالمين", [12, 22])
    assert out["ok"] is True


def test_a_stop_not_in_the_verse_is_invalid():
    assert m.waqf_check("نص", "غير موجود", [1])["valid"] is False


# ---- 711
def test_blanks_are_cut_on_the_chosen_words():
    out = m.fill_blanks("إنما الأعمال بالنيات", ["بالنيات"])
    assert out["ok"] is True and out["prompt"].count("____") == 1
    assert "بالنيات" not in out["prompt"]


def test_a_word_not_in_the_text_makes_no_blank():
    assert m.fill_blanks("نص", ["كلمة أخرى"])["ok"] is False


def test_a_wrong_blank_shows_the_effect_on_the_meaning():
    out = m.check_blanks(["النيات"], ["بالنيات"], {"بالنيات": "الباء باء السببية"})
    assert out["ok"] is False and "باء السببية" in out["verdict"]


def test_correct_blanks_pass():
    assert m.check_blanks(["بالنيات"], ["بالنيات"])["ok"] is True


# ---- 713
def test_the_weekly_plan_respects_busy_days():
    out = m.weekly_plan(70, ["السبت", "الأحد", "الاتنين"], busy_days=["الأحد"])
    assert out["plan"]["الأحد"] < out["plan"]["السبت"]
    assert round(sum(out["plan"].values()), 1) == 70.0


def test_a_plan_without_days_is_refused():
    assert m.weekly_plan(70, [])["plan"] == {}


# ---- 716
def test_the_matching_text_is_recalled_for_a_ruling():
    out = m.match_text_to_ruling("النية شرط في الأعمال",
                                 [{"text": "إنما الأعمال بالنيات", "reference": "حديث"}])
    assert out["found"] is True and out["reference"] == "حديث"


def test_no_stored_text_matching_is_declared_a_memory_gap():
    out = m.match_text_to_ruling("مسألة في الإرث", [{"text": "إنما الأعمال بالنيات"}])
    assert out["found"] is False and "نقص حفظ" in out["verdict"]


# ---- 718
def test_a_vowel_change_that_flips_the_meaning_is_explained():
    out = m.diacritic_meaning_effect("عَلِمَ", "عَلَمَ")
    assert out["changed"] is True and out["kind"] == "ضبط"
    assert "المعنى بيتبدّل" in out["verdict"]


def test_the_same_word_reports_no_change():
    assert m.diacritic_meaning_effect("عَلِمَ", "عَلِمَ")["changed"] is False


def test_a_letter_difference_is_not_a_vowel_issue():
    assert m.diacritic_meaning_effect("عَلِمَ", "كَتَبَ")["kind"] == "حروف"


# ---- 720
def test_the_position_is_saved_and_resumed():
    saved = m.save_position({}, 42)
    out = m.resume_session(saved)
    assert out["position"] == 42 and out["can_move"] is True


def test_a_fresh_session_starts_from_the_beginning():
    out = m.resume_session(None)
    assert out["position"] is None and "من الأول" in out["verdict"]


# ---- 722
def test_repeated_rule_errors_are_grouped_under_one_rule():
    out = m.group_by_rule([{"rule": "إدغام", "place": "أ"},
                           {"rule": "إدغام", "place": "ب"},
                           {"rule": "إخفاء", "place": "ج"}])
    assert list(out["repeated"]) == ["إدغام"] and "حكم واحد" in out["verdict"]


def test_a_single_error_is_not_grouped():
    assert m.group_by_rule([{"rule": "إدغام"}])["repeated"] == {}


# ---- 723
def test_the_daily_review_is_split_into_short_rounds():
    out = m.split_rounds(30, round_minutes=10, break_minutes=2)
    assert len(out["rounds"]) == 3 and out["rounds"][0]["length"] == 10.0
    assert out["rounds"][1]["start"] == 12.0


def test_zero_time_makes_no_rounds():
    assert m.split_rounds(0)["rounds"] == []


# ---- 730
def test_an_old_phone_gets_the_light_mode_and_it_is_saved():
    out = m.light_mode({"ram_mb": 2048})
    assert out["light"] is True and out["settings"]["animations"] is False
    assert out["settings"]["saved"] is True


def test_a_strong_phone_does_not_need_light_mode():
    assert m.light_mode({"ram_mb": 8192})["light"] is False


# ---- 732
def test_only_the_chosen_lessons_are_downloaded():
    out = m.offline_pack([{"title": "درس١", "size_mb": 20}])
    assert out["ok"] is True and out["need"] == 20.0


def test_not_enough_space_after_clearing_old_packs_is_refused():
    out = m.offline_pack([{"title": "درس", "size_mb": 60}],
                         [{"id": "p1", "size_mb": 20, "stale": True}], free_mb=30)
    assert out["ok"] is False and "محتاج 60" in out["verdict"]


def test_stale_packs_are_freed_to_make_room():
    out = m.offline_pack([{"title": "درس", "size_mb": 45}],
                         [{"id": "p1", "size_mb": 20, "stale": True}], free_mb=30)
    assert out["ok"] is True and out["freed"] == 20.0
