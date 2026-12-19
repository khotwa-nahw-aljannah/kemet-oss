from kemet_ext import teacher_schedule as T


def test_each_teacher_gets_an_independent_card():
    out = T.teacher_card("أستاذ محمود", "فقه", "واتساب")
    assert out["independent_card"] is True and out["contact"] == "واتساب"


def test_a_teacher_card_needs_the_subject():
    assert T.teacher_card("أستاذ محمود", "")["ok"] is False


def test_work_is_assigned_to_the_teacher_card():
    card = T.teacher_card("أستاذ محمود", "فقه")
    out = T.assign_to_teacher(card, "واجب", "حل تمارين الوضوء")
    assert out["teacher"] == "أستاذ محمود" and out["title"] == "حل تمارين الوضوء"


def test_assignment_without_a_card_is_refused():
    assert T.assign_to_teacher({}, "واجب", "عنوان")["ok"] is False


def test_a_center_slot_records_center_group_and_time():
    out = T.center_slot("سنتر النور", "فرع دمياط", "مجموعة أ", "السبت", "16:30")
    assert out["center"] == "سنتر النور" and out["start"] == "16:30"


def test_a_center_slot_needs_its_group():
    assert T.center_slot("سنتر", "فرع", "", "السبت", "16:30")["ok"] is False


def test_a_center_slot_needs_a_valid_time():
    assert T.center_slot("سنتر", "فرع", "أ", "السبت", "٢٥:00")["ok"] is False


def test_the_weekly_table_groups_by_day():
    slots = [T.center_slot("سنتر", "فرع", "أ", "السبت", "16:00"),
             T.center_slot("سنتر", "فرع", "ب", "السبت", "18:00")]
    out = T.weekly_table(slots)
    assert len(out["days"]["السبت"]) == 2 and out["unified"] is True


def test_near_slots_are_flagged_as_close():
    slots = [T.center_slot("سنتر", "فرع", "أ", "السبت", "16:00"),
             T.center_slot("سنتر", "فرع", "ب", "السبت", "16:45")]
    out = T.weekly_table(slots)
    assert out["close_pairs"] and out["close_pairs"][0]["day"] == "السبت"


def test_an_empty_week_is_refused():
    assert T.weekly_table([])["ok"] is False


def test_confirmation_needs_a_reminder_first():
    assert T.confirm_slot(reminder_sent=False, confirmed_at="١٠:٠٠")["ok"] is False


def test_a_confirmed_slot_keeps_its_date():
    out = T.confirm_slot(True, "السبت ١٠:٠٠")
    assert out["confirmed"] is True and out["confirmed_at"] == "السبت ١٠:٠٠"


def test_a_reported_change_is_recorded_as_a_change():
    out = T.confirm_slot(True, changed=True)
    assert out["confirmed"] is False and out["changed"] is True


def test_an_online_lesson_needs_its_platform_link():
    assert T.attendance_mode("أونلاين", link="")["ok"] is False


def test_an_online_lesson_with_a_link_passes():
    out = T.attendance_mode("أونلاين", link="https://meet/1")
    assert out["mode"] == "أونلاين" and out["link"].endswith("/1")


def test_an_in_person_lesson_needs_its_place():
    assert T.attendance_mode("حضور", place="")["ok"] is False


def test_an_unknown_attendance_mode_is_refused():
    assert T.attendance_mode("تسجيل", place="x")["ok"] is False


def test_the_monthly_report_counts_each_state():
    out = T.monthly_attendance([{"state": "حاضر"}, {"state": "غائب"},
                                {"state": "مؤجل"}, {"state": "حاضر"}], "أستاذ محمود")
    assert out["counts"]["حاضر"] == 2 and out["counts"]["غائب"] == 1


def test_the_monthly_report_is_sendable_text():
    out = T.monthly_attendance([{"state": "حاضر"}], "أستاذ محمود")
    assert out["text"].startswith("أستاذ محمود:")


def test_the_monthly_report_needs_a_teacher():
    assert T.monthly_attendance([], "")["ok"] is False


def test_a_postponed_lesson_is_not_an_absence():
    out = T.mark_attendance("مؤجل")
    assert out["counts_as_absence"] is False


def test_an_absence_is_counted_as_absence():
    assert T.mark_attendance("غائب")["counts_as_absence"] is True


def test_an_unknown_attendance_state_is_refused():
    assert T.mark_attendance("متأخر")["ok"] is False


def test_a_missed_lesson_is_tied_to_its_replacement():
    out = T.compensate("السبت ١٦:٠٠", "الثلاثاء ١٨:٠٠")
    assert out["original"] and out["replacement"] and out["one_card"] is True


def test_compensation_needs_both_slots():
    assert T.compensate("السبت", "")["ok"] is False


def test_a_teacher_cancellation_drops_the_reminder_but_keeps_the_log():
    out = T.teacher_cancel("السبت ١٦:٠٠", "الخميس")
    assert out["reminder_active"] is False and out["kept_in_log"] is True


def test_a_teacher_cancellation_needs_its_date():
    assert T.teacher_cancel("السبت", "")["ok"] is False


def test_overlapping_lessons_are_detected():
    existing = [{"day": "السبت", "start": "16:00", "end": "17:30", "teacher": "أستاذ محمود"}]
    out = T.conflict_check({"day": "السبت", "start": "17:00", "end": "18:00"}, existing)
    assert out["conflict"] is True and out["clashes"][0]["teacher"] == "أستاذ محمود"


def test_separate_lessons_do_not_conflict():
    existing = [{"day": "السبت", "start": "16:00", "end": "17:00"}]
    out = T.conflict_check({"day": "السبت", "start": "18:00", "end": "19:00"}, existing)
    assert out["conflict"] is False


def test_lessons_on_different_days_do_not_conflict():
    existing = [{"day": "الأحد", "start": "16:00", "end": "17:00"}]
    out = T.conflict_check({"day": "السبت", "start": "16:30", "end": "17:30"}, existing)
    assert out["conflict"] is False


def test_a_slot_ending_before_it_starts_is_refused():
    out = T.conflict_check({"day": "السبت", "start": "18:00", "end": "17:00"}, [])
    assert out["ok"] is False


def test_an_exceptional_lesson_does_not_change_the_weekly_table():
    out = T.exceptional_slot("أستاذ محمود", "فقه", "باب الصلاة", "20:00")
    assert out["modifies_weekly"] is False and out["one_off"] is True


def test_an_exceptional_lesson_needs_its_topic():
    assert T.exceptional_slot("أستاذ محمود", "فقه", "", "20:00")["ok"] is False
