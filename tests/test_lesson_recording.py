from kemet_ext import lesson_recording as R


def test_a_short_recording_needs_no_chunking():
    out = R.accept_recording(45, 120)
    assert out["ok"] is True and out["needs_chunking"] is False


def test_a_long_recording_is_split_before_processing():
    assert R.accept_recording(150, 400)["needs_chunking"] is True


def test_an_invalid_duration_is_refused():
    assert R.accept_recording("كبير", 20)["ok"] is False


def test_the_chunk_plan_covers_the_whole_recording():
    out = R.chunk_plan(45, 15)
    assert out["count"] == 3 and out["covers_all"] is True
    assert out["chunks"][-1]["end_min"] == 45


def test_a_partial_last_chunk_is_shorter():
    out = R.chunk_plan(40, 15)
    assert out["chunks"][-1]["end_min"] == 40


def test_an_invalid_chunk_length_is_refused():
    assert R.chunk_plan(40, 0)["ok"] is False


def test_speakers_get_temporary_labels_only():
    out = R.speaker_labels(2)
    assert out["labels"] == ["متحدث 1", "متحدث 2"] and out["assume_identity"] is False


def test_a_bad_speaker_count_is_refused():
    assert R.speaker_labels(0)["ok"] is False


def test_a_topic_marker_carries_its_confidence():
    out = R.topic_marker("باب الصلاة", "00:12:30", 0.9)
    assert out["confidence"] == 0.9 and out["needs_review"] is False


def test_a_low_confidence_marker_needs_review():
    assert R.topic_marker("باب", "00:01:00", 0.4)["needs_review"] is True


def test_a_confidence_outside_the_range_is_refused():
    assert R.topic_marker("باب", "00:01:00", 1.4)["ok"] is False


def test_a_timeline_entry_is_seekable():
    out = R.timeline_entry("نص الفقرة", "00:01:00", "00:02:00")
    assert out["seekable"] is True and out["start"] == "00:01:00"


def test_a_timeline_entry_needs_its_times():
    assert R.timeline_entry("نص", "00:01:00", "")["ok"] is False


def test_an_unclear_passage_is_flagged_not_guessed():
    out = R.clarity_gate(0.4)
    assert out["unclear"] is True and out["guess_text"] is False


def test_a_clear_passage_passes_the_gate():
    assert R.clarity_gate(0.95)["flag_for_review"] is False


def test_an_invalid_clarity_score_is_refused():
    assert R.clarity_gate("واضح")["ok"] is False


def test_an_uncertain_word_can_be_played_back():
    out = R.review_segment("الاستصحاب", "00:04:10")
    assert out["play_clip"] is True and out["time"] == "00:04:10"


def test_a_review_segment_needs_its_time():
    assert R.review_segment("كلمة", "")["ok"] is False


def test_student_questions_are_extracted_with_their_time():
    out = R.student_questions([{"text": "هل النية شرط؟", "time": "00:03:00"},
                               {"text": "نكمل الدرس", "time": "00:05:00"}])
    assert out["count"] == 1 and out["questions"][0]["time"] == "00:03:00"


def test_an_extracted_question_is_not_merged_with_its_answer():
    out = R.student_questions([{"text": "لماذا الوضوء شرط؟"}])
    assert out["questions"][0]["answer_merged"] is False


def test_a_question_list_can_be_empty_without_error():
    out = R.student_questions([])
    assert out["ok"] is True and out["count"] == 0


def test_an_explicit_exam_hint_is_recognised():
    out = R.exam_hint("خد بالك ده مهم", "00:20:00")
    assert out["explicit"] is True and out["invented_expectation"] is False


def test_a_plain_sentence_is_not_an_exam_hint():
    assert R.exam_hint("نكمل الدرس")["explicit"] is False


def test_a_hint_needs_text():
    assert R.exam_hint("")["ok"] is False


def test_a_gap_in_the_recording_is_detected():
    out = R.detect_gaps([0, 10, 60, 70], 10)
    assert out["gaps"] and out["ask_student_to_check"] is True


def test_an_even_recording_has_no_gaps():
    out = R.detect_gaps([0, 10, 20, 30], 10)
    assert out["gaps"] == []


def test_an_invalid_time_is_refused():
    assert R.detect_gaps([0, "متأخر"], 10)["ok"] is False


def test_chunk_status_separates_completed_from_failed():
    out = R.chunk_status(["مكتمل", "متعثر", "مكتمل"])
    assert out["completed"] == [1, 3] and out["failed"] == [2]
    assert out["retry_failed_only"] is True


def test_an_unknown_chunk_status_is_refused():
    assert R.chunk_status(["جاري"])["ok"] is False


def test_resume_starts_from_the_next_chunk():
    out = R.resume(3, "task-1")
    assert out["next_chunk"] == 4 and out["redo_completed"] is False


def test_resume_needs_the_task_id():
    assert R.resume(3, "")["ok"] is False


def test_lessons_are_merged_in_date_order_with_sources():
    out = R.merge_lessons([{"date": "٢", "text": "الثاني", "source": "حصة ٢"},
                           {"date": "١", "text": "الأول", "source": "حصة ١"}])
    assert out["lessons"][0]["text"] == "الأول" and out["keep_source"] is True


def test_merging_needs_linked_recordings():
    assert R.merge_lessons([])["ok"] is False


def test_spoken_definitions_are_extracted_for_review():
    out = R.spoken_definitions([{"text": "الوضوء هو استعمال ماء طهور", "time": "00:02:00"}])
    assert out["count"] == 1 and out["definitions"][0]["needs_review"] is True


def test_spoken_divisions_are_extracted_with_their_context():
    out = R.spoken_divisions([{"text": "ينقسم إلى قسمين", "time": "00:06:00"}])
    assert out["count"] == 1 and out["divisions"][0]["time"] == "00:06:00"


def test_a_plain_line_is_not_a_division():
    assert R.spoken_divisions([{"text": "نكمل"}])["count"] == 0


def test_a_topic_note_shows_with_its_topic():
    out = R.topic_note("الطهارة", "00:07:00", "المدرس شدد على الشروط")
    assert out["shown_with_topic"] is True


def test_a_topic_note_needs_its_topic():
    assert R.topic_note("", "00:07:00", "ملاحظة")["ok"] is False


def test_the_agents_summary_is_labelled_apart_from_the_teachers_words():
    out = R.separate_summary("كلام المدرس", "تلخيصي")
    assert out["labelled_as_summary"] is True and "تلخيص كيميت" in out["text"]


def test_a_summary_can_be_extraction_only():
    out = R.separate_summary("كلام المدرس")
    assert out["labelled_as_summary"] is False


def test_homework_from_a_recording_waits_for_confirmation():
    out = R.homework_from_recording("حل تمارين ٤", "01:20:00")
    assert out["saved"] is False and out["needs_confirmation"] is True


def test_confirmed_homework_is_saved():
    assert R.homework_from_recording("حل تمارين ٤", "01:20:00", confirmed=True)["saved"] is True


def test_a_spoken_due_date_creates_no_reminder_before_confirmation():
    out = R.due_date_spoken("التسليم الخميس")
    assert out["reminder_created"] is False and out["needs_confirmation"] is True


def test_a_confirmed_due_date_creates_the_reminder():
    out = R.due_date_spoken("التسليم الخميس", confirmed=True)
    assert out["reminder_created"] is True


def test_a_due_date_phrase_is_required():
    assert R.due_date_spoken("")["ok"] is False


def test_segments_are_linked_to_page_ranges():
    out = R.link_pages("00:10:00", "00:20:00", "١٢-١٨")
    assert out["pages"] == "١٢-١٨" and out["reviewed"] is False


def test_page_linking_needs_both_the_segment_and_the_range():
    assert R.link_pages("00:10:00", "00:20:00", "")["ok"] is False


def test_a_transcript_difference_is_shown_without_auto_correction():
    out = R.transcript_diff("الوضوء شرط", "الوضوء ركن")
    assert out["auto_correct"] is False and out["differences"][0]["written"] == "ركن"


def test_an_identical_transcript_has_no_differences():
    out = R.transcript_diff("نفس النص", "نفس النص")
    assert out["identical"] is True


def test_recording_without_permission_cannot_be_shared():
    out = R.recording_consent("غير مسموح")
    assert out["may_share"] is False and out["block_sharing"] is True


def test_an_unknown_permission_state_is_refused():
    assert R.recording_consent("يمكن")["ok"] is False
