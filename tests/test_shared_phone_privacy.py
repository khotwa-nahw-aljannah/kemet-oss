from kemet_ext import shared_phone_privacy as S


def test_a_shared_device_hides_details():
    out = S.hide_details_on_open({"shared_device": True})
    assert out["collapsed"] is True and "مخفية" in out["verdict"]


def test_a_personal_device_shows_details():
    assert S.hide_details_on_open({"shared_device": False})["collapsed"] is False


def test_details_need_a_session_state():
    assert S.hide_details_on_open({})["ok"] is False


def test_a_long_idle_session_locks():
    assert S.auto_lock(120)["lock"] is True


def test_a_short_idle_session_stays_open():
    assert S.auto_lock(10)["lock"] is False


def test_auto_lock_can_be_disabled():
    assert S.auto_lock(999, enabled=False)["lock"] is False


def test_a_negative_idle_is_refused():
    assert S.auto_lock(-1)["ok"] is False


def test_messages_from_another_device_with_the_same_number_are_dropped():
    out = S.filter_own_number([{"from": "2010", "account": "a"},
                               {"from": "2010", "account": "b"}], "2010", "a")
    assert out["dropped"] == 1 and out["kept"] == 1


def test_messages_from_the_current_account_are_kept():
    out = S.filter_own_number([{"from": "2010", "account": "a"}], "2010", "a")
    assert out["dropped"] == 0


def test_filtering_needs_number_and_account():
    assert S.filter_own_number([{"from": "1"}], "", "a")["ok"] is False


def test_filtering_needs_messages():
    assert S.filter_own_number([], "1", "a")["ok"] is False


def test_family_mode_hides_grades():
    assert S.silent_read_mode("عائلة")["show_grades"] is False


def test_normal_mode_shows_grades():
    assert S.silent_read_mode("عادي")["show_grades"] is True


def test_an_unknown_display_mode_is_refused():
    assert S.silent_read_mode("غريب")["ok"] is False


def test_a_sensitive_action_needs_the_passcode():
    out = S.passcode_gate("سجل الأداء", provided=False)
    assert out["ok"] is False and out["needs_passcode"] is True


def test_a_sensitive_action_passes_with_the_passcode():
    assert S.passcode_gate("سجل الأداء", provided=True)["ok"] is True


def test_an_ordinary_action_needs_no_passcode():
    out = S.passcode_gate("سؤال جديد", provided=False)
    assert out["ok"] is True and out["needs_passcode"] is False


def test_a_passcode_gate_needs_an_action():
    assert S.passcode_gate("", provided=True)["ok"] is False


def test_family_mode_hides_the_error_history():
    assert S.hide_error_history("عائلة")["show"] is False


def test_normal_mode_shows_the_error_history():
    assert S.hide_error_history("عادي")["show"] is True


def test_a_quick_wipe_needs_confirmation():
    out = S.quick_wipe(False)
    assert out["wiped"] is False and "مسح" in out["prompt"]


def test_a_confirmed_wipe_keeps_progress():
    out = S.quick_wipe(True)
    assert out["wiped"] is True and "التقدم محفوظ" in out["kept"]


def test_personal_notes_stay_out_of_study_views():
    out = S.separate_notes("شخصي")
    assert out["in_study_view"] is False


def test_study_notes_appear_in_study_views():
    assert S.separate_notes("دراسي")["in_study_view"] is True


def test_an_unknown_note_kind_is_refused():
    assert S.separate_notes("عشوائي")["ok"] is False


def test_an_incognito_window_expires():
    out = S.incognito_window(10, now=0)
    assert out["until"] == 600 and out["save_history"] is False


def test_an_incognito_window_has_a_limit():
    assert S.incognito_window(120)["ok"] is False


def test_an_incognito_window_needs_a_positive_duration():
    assert S.incognito_window(0)["ok"] is False


def test_the_history_command_is_blocked_in_private_mode():
    out = S.history_command_allowed("/history", "خاص")
    assert out["ok"] is False and out["blocked"] is True


def test_the_history_command_works_in_normal_mode():
    assert S.history_command_allowed("/history", "عادي")["ok"] is True


def test_an_unknown_command_mode_is_refused():
    assert S.history_command_allowed("/history", "؟")["ok"] is False


def test_admin_commands_only_from_the_active_session():
    out = S.admin_command_scope({"id": "s1"}, "s1")
    assert out["ok"] is True


def test_admin_commands_from_another_session_are_blocked():
    out = S.admin_command_scope({"id": "s2"}, "s1")
    assert out["ok"] is False and out["blocked"] is True


def test_admin_scope_needs_a_session_id():
    assert S.admin_command_scope({}, "s1")["ok"] is False


def test_the_exit_command_closes_the_session():
    out = S.logout_on_command("/خروج")
    assert out["closed"] is True and out["clear_context"] is True


def test_another_command_does_not_close_the_session():
    assert S.logout_on_command("/سؤال")["closed"] is False


def test_a_very_young_student_needs_a_guardian():
    out = S.age_gate(10)
    assert out["ok"] is False and out["needs_guardian"] is True


def test_a_minor_without_consent_needs_a_guardian():
    out = S.age_gate(16)
    assert out["ok"] is False and out["needs_guardian"] is True


def test_a_minor_with_consent_is_activated():
    assert S.age_gate(16, guardian_consent=True)["ok"] is True


def test_an_adult_is_activated():
    assert S.age_gate(20)["ok"] is True


def test_an_invalid_age_is_refused():
    assert S.age_gate("كبير")["ok"] is False


def test_guardian_consent_is_recorded_with_its_scope():
    out = S.guardian_consent({"guardian_name": "والده", "at": 10, "scopes": ["ذاكرة", "إشعارات"]})
    assert out["ok"] is True and len(out["scopes"]) == 2


def test_an_incomplete_consent_is_refused():
    out = S.guardian_consent({"guardian_name": "والده"})
    assert out["ok"] is False and "at" in out["missing"]


def test_no_consent_is_refused():
    assert S.guardian_consent({})["ok"] is False


def test_unnecessary_personal_fields_are_blocked():
    out = S.data_minimization(["المادة", "الرقم القومي"])
    assert out["ok"] is False and out["extra"] == ["الرقم القومي"]


def test_necessary_fields_pass():
    assert S.data_minimization(["المادة", "الصف"])["ok"] is True


def test_data_minimization_needs_fields():
    assert S.data_minimization([])["ok"] is False


def test_emotional_content_is_not_stored():
    out = S.sensitive_memory_block("عندي مشكلة أسرية كبيرة")
    assert out["ok"] is False and out["blocked"] is True


def test_study_content_can_be_stored():
    assert S.sensitive_memory_block("الوضوء شرط لصحة الصلاة")["ok"] is True


def test_an_empty_text_cannot_be_checked():
    assert S.sensitive_memory_block("")["ok"] is False
