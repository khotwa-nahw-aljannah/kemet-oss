from kemet_ext import homework_tracker as H


def test_a_homework_card_records_teacher_subject_and_date():
    out = H.homework_card("حل تمارين ١-٥", "أستاذ محمود", "فقه", "السبت")
    assert out["teacher"] == "أستاذ محمود" and out["received_at"] == "السبت"


def test_a_homework_card_needs_its_text():
    assert H.homework_card("", "أستاذ", "فقه", "السبت")["ok"] is False


def test_a_homework_card_needs_the_received_date():
    assert H.homework_card("نص", "أستاذ", "فقه", "")["ok"] is False


def test_a_multi_part_assignment_is_split():
    out = H.split_items("السؤال الأول؛ السؤال الثاني\nالسؤال الثالث")
    assert out["count"] == 3 and out["original_text"]


def test_a_single_instruction_is_not_split():
    assert H.split_items("حل التمرين")["ok"] is False


def test_an_obligatory_item_must_be_done():
    out = H.obligation("إلزامي")
    assert out["must_do"] is True and out["ask_teacher"] is False


def test_an_optional_item_need_not_be_done():
    out = H.obligation("اختياري")
    assert out["must_do"] is False


def test_an_unstated_obligation_becomes_a_question_to_the_teacher():
    out = H.obligation("إلزامي", stated=False)
    assert out["kind"] == "غير مؤكد" and out["ask_teacher"] is True


def test_an_unknown_obligation_word_is_refused():
    assert H.obligation("مهم")["ok"] is False


def test_a_direct_channel_means_the_teacher_sent_it():
    out = H.source_channel("المدرس مباشرة", "أستاذ محمود")
    assert out["from_teacher"] is True


def test_a_forwarded_assignment_is_not_from_the_teacher():
    assert H.source_channel("منقول", "زميل")["from_teacher"] is False


def test_an_unknown_channel_is_refused():
    assert H.source_channel("فيسبوك")["ok"] is False


def test_extracted_text_is_previewed_before_items_are_created():
    out = H.confirm_text("حل التمارين", approved=False)
    assert out["created"] is False and out["needs_approval"] is True


def test_approved_text_creates_the_items():
    assert H.confirm_text("حل التمارين", approved=True)["created"] is True


def test_confirmation_needs_extracted_text():
    assert H.confirm_text("", approved=True)["ok"] is False


def test_the_delivery_form_is_recorded():
    out = H.delivery_form("كراسة")
    assert out["form"] == "كراسة" and out["show_before_due"] is True


def test_an_unknown_delivery_form_is_refused():
    assert H.delivery_form("إيميل")["ok"] is False


def test_the_required_count_is_separated_from_the_available_ones():
    out = H.required_count("١٠", "٣")
    assert out["required"] == 3 and out["available"] == 10 and out["separated"] is True


def test_requiring_more_than_available_is_refused():
    assert H.required_count("٣", "٥")["ok"] is False


def test_a_required_count_is_needed():
    assert H.required_count("١٠", "")["ok"] is False


def test_a_review_slot_records_its_questions():
    out = H.review_slot("السبت القادم", ["سؤال ٣"])
    assert out["date"] == "السبت القادم" and out["questions"] == ["سؤال ٣"]


def test_a_review_slot_needs_a_date():
    assert H.review_slot("")["ok"] is False


def test_an_amendment_shows_added_and_removed_items():
    out = H.detect_amendment(["سؤال ١", "سؤال ٢"], ["سؤال ١", "سؤال ٣"])
    assert out["added"] == ["سؤال ٣"] and out["removed"] == ["سؤال ٢"]


def test_an_amendment_shows_modified_items():
    out = H.detect_amendment(["حل ١٠ أسئلة"], ["حل ٥ أسئلة"])
    assert out["modified"] and out["modified"][0]["old"] == "حل ١٠ أسئلة"


def test_an_amendment_needs_both_versions():
    assert H.detect_amendment([], ["سؤال"])["ok"] is False


def test_partial_submission_keeps_the_homework_open():
    out = H.partial_submission([{"title": "سؤال ١", "state": "سُلّم"},
                                {"title": "سؤال ٢", "state": "قيد الحل"}])
    assert out["closed"] is False and out["pending"] == ["سؤال ٢"]


def test_a_fully_submitted_homework_is_closed():
    out = H.partial_submission([{"title": "سؤال ١", "state": "سُلّم"}])
    assert out["closed"] is True


def test_an_item_with_an_unknown_state_is_refused():
    assert H.partial_submission([{"title": "سؤال", "state": "خلصت"}])["ok"] is False


def test_sending_is_separate_from_teacher_confirmation():
    out = H.receipt(sent=True, teacher_confirmed=False)
    assert out["sent"] is True and out["teacher_confirmed"] is False


def test_confirmation_without_sending_is_refused():
    assert H.receipt(sent=False, teacher_confirmed=True)["ok"] is False


def test_a_correction_is_tied_to_its_question_number():
    out = H.attach_correction("٣", "راجع الشرط")
    assert out["question_no"] == "٣" and out["note"] == "راجع الشرط"


def test_a_correction_needs_its_question():
    assert H.attach_correction("", "ملاحظة")["ok"] is False


def test_an_unclear_correction_gets_a_suggested_question():
    out = H.unclear_correction("علامة غير واضحة")
    assert out["suggested_question"].startswith("ممكن توضيح")


def test_an_unclear_correction_needs_its_note():
    assert H.unclear_correction("")["ok"] is False


def test_the_due_date_comes_from_the_teacher_or_the_written_instruction():
    out = H.due_date("الخميس", "المدرس")
    assert out["default_used"] is False


def test_an_unapproved_due_date_source_is_refused():
    assert H.due_date("الخميس", "توقعي")["ok"] is False


def test_an_extension_records_both_dates_and_cancels_old_reminders():
    out = H.extend_deadline("الخميس", "الأحد", "سفر")
    assert out["cancel_old_reminders"] is True and out["new"] == "الأحد"


def test_an_extension_without_a_change_is_refused():
    assert H.extend_deadline("الخميس", "الخميس")["ok"] is False


def test_following_up_a_note_records_its_state():
    out = H.follow_up("راجع الشرط", "أعد حل سؤال ٣", done=True, reviewed_at="الأحد")
    assert out["done"] is True and out["reviewed_at"] == "الأحد"


def test_follow_up_needs_an_action():
    assert H.follow_up("ملاحظة", "", done=False)["ok"] is False


def test_the_model_answer_never_replaces_the_students_answer():
    out = H.model_answer("حل نموذجي", "المدرس", ["٣"])
    assert out["replaces_student_answer"] is False


def test_the_model_answer_needs_its_source():
    assert H.model_answer("حل", "")["ok"] is False


def test_two_assignments_due_the_same_day_suggest_asking():
    out = H.clash_priority({"due": "الخميس", "source": "المدرس أ"},
                           {"due": "الخميس", "source": "المدرس ب"})
    assert out["same_day"] is True and out["drop_one"] is False
    assert "اسأل" in out["suggestion"]


def test_different_due_days_are_not_a_clash():
    out = H.clash_priority({"due": "الخميس", "source": "أ"}, {"due": "الأحد", "source": "ب"})
    assert out["same_day"] is False


def test_a_clash_needs_each_source():
    assert H.clash_priority({"due": "الخميس"}, {"due": "الخميس", "source": "ب"})["ok"] is False


def test_the_weekly_report_counts_one_teachers_assignments():
    out = H.weekly_report("أستاذ محمود", [{"title": "واجب ١", "parts": 3},
                                          {"title": "واجب ٢"}])
    assert out["count"] == 2 and out["rows"][0]["parts"] == 3


def test_the_weekly_report_needs_the_teacher():
    assert H.weekly_report("", [])["ok"] is False


def test_a_board_photo_is_reviewed_before_being_saved():
    out = H.board_photo("حل ١-٥", ["١", "٢"])
    assert out["saved"] is False and out["needs_review"] is True


def test_a_confirmed_board_photo_is_saved_with_its_numbers():
    out = H.board_photo("حل ١-٥", ["١", "٢"], confirmed=True)
    assert out["saved"] is True and out["numbers"] == ["١", "٢"]


def test_a_board_photo_needs_extracted_instructions():
    assert H.board_photo("")["ok"] is False
