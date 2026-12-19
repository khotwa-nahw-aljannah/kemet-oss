from kemet_ext import guardian_notice as G


def test_allowed_fields_pass():
    out = G.allowed_guardian_report(["عدد جلسات المذاكرة", "الالتزام بالجدول"])
    assert out["ok"] is True and len(out["fields"]) == 2


def test_a_forbidden_field_is_blocked():
    out = G.allowed_guardian_report(["قائمة الأخطاء"])
    assert out["ok"] is False and out["extra"] == ["قائمة الأخطاء"]


def test_allowed_report_needs_fields():
    assert G.allowed_guardian_report([])["ok"] is False


def test_chat_texts_are_blocked():
    out = G.no_chat_texts({"chat_text": "سؤال الطالب"})
    assert out["ok"] is False and out["blocked"] is True


def test_a_clean_notice_has_no_chat_texts():
    assert G.no_chat_texts({"text": "عدد الجلسات ٣"})["ok"] is True


def test_chat_text_check_needs_payload():
    assert G.no_chat_texts({})["ok"] is False


def test_detailed_grades_are_blocked():
    out = G.no_detailed_grades({"detailed_grades": [90, 40]})
    assert out["ok"] is False and out["blocked"] is True


def test_errors_are_blocked_in_the_notice():
    assert G.no_detailed_grades({"errors": ["سؤال ٣"]})["ok"] is False


def test_a_summary_notice_passes():
    assert G.no_detailed_grades({"sessions": 3})["ok"] is True


def test_the_student_must_be_told_first():
    out = G.pre_notice(False, "تقرير أسبوعي")
    assert out["ok"] is False and out["blocked"] is True


def test_a_pre_notified_message_passes():
    assert G.pre_notice(True, "تقرير أسبوعي")["ok"] is True


def test_a_pre_notice_needs_text():
    assert G.pre_notice(True, "")["ok"] is False


def test_the_limits_are_explained_plainly():
    out = G.limits_explained()
    assert out["ok"] is True and "ما بيوصلهوش" in out["text"]


def test_activation_needs_the_students_setting():
    out = G.require_student_setting({"student_enabled": False})
    assert out["ok"] is False and out["blocked"] is True


def test_activation_needs_notice_kinds():
    assert G.require_student_setting({"student_enabled": True})["ok"] is False


def test_a_full_setting_activates():
    out = G.require_student_setting({"student_enabled": True, "kinds": ["أسبوعي"]})
    assert out["ok"] is True


def test_a_temporary_pause_auto_resumes():
    out = G.pause_guardian_notices("مؤقت")
    assert out["paused"] is True and "تلقائي" in out["resume"]


def test_a_permanent_pause_needs_the_student():
    out = G.pause_guardian_notices("نهائي")
    assert out["paused"] is True and "بطلب جديد" in out["resume"]


def test_an_unknown_pause_mode_is_refused():
    assert G.pause_guardian_notices("شوية")["ok"] is False


def test_personal_information_is_blocked():
    out = G.no_personal_social({"text": "حالته النفسية تعبانة"})
    assert out["ok"] is False and out["hits"]


def test_neutral_content_passes():
    assert G.no_personal_social({"text": "عدد الجلسات ٣"})["ok"] is True


def test_personal_check_needs_payload():
    assert G.no_personal_social({})["ok"] is False


def test_accusing_wording_is_blocked():
    out = G.balanced_wording("الطالب مهمل دايمًا")
    assert out["ok"] is False and "مهمل" in out["hits"]


def test_a_factual_wording_passes():
    assert G.balanced_wording("لم يكمل الجلسة المقررة الأسبوع ده")["ok"] is True


def test_wording_check_needs_text():
    assert G.balanced_wording("")["ok"] is False


def test_specific_errors_are_blocked():
    out = G.no_specific_errors({"specific_errors": ["خطأ نحوي"]})
    assert out["ok"] is False and out["blocked"] is True


def test_a_notice_without_specific_errors_passes():
    assert G.no_specific_errors({"sessions": 2})["ok"] is True


def test_the_guardian_channel_must_be_separate():
    out = G.separate_channel("نفس رقم الطالب")
    assert out["ok"] is False and out["blocked"] is True


def test_a_separate_channel_passes():
    assert G.separate_channel("قناة مستقلة")["ok"] is True


def test_an_unknown_channel_is_refused():
    assert G.separate_channel("قناة تالتة")["ok"] is False


def test_a_settings_change_needs_student_notice():
    out = G.alert_student_on_change({"kind": "تفعيل"})
    assert out["ok"] is False and out["blocked"] is True


def test_a_notified_change_passes():
    assert G.alert_student_on_change({"kind": "تفعيل", "student_notified": True})["ok"] is True


def test_change_alert_needs_a_change():
    assert G.alert_student_on_change({})["ok"] is False


def test_instant_alerts_are_blocked():
    out = G.no_instant_alerts({"instant": True})
    assert out["ok"] is False and out["blocked"] is True


def test_periodic_reports_pass():
    assert G.no_instant_alerts({"instant": False})["ok"] is True


def test_destination_is_explained():
    out = G.destination_clarity({"recipient": "ولي الأمر", "channel": "واتساب"})
    assert out["ok"] is True and "واتساب" in out["verdict"]


def test_an_unclear_destination_is_refused():
    assert G.destination_clarity({"recipient": "ولي الأمر"})["ok"] is False


def test_links_are_blocked_in_guardian_notices():
    out = G.no_links_or_files({"text": "شوف https://x.test"})
    assert out["ok"] is False and out["links"] == 1


def test_attachments_are_blocked():
    assert G.no_links_or_files({"text": "تقرير", "attachments": ["a.pdf"]})["ok"] is False


def test_a_plain_text_notice_passes():
    assert G.no_links_or_files({"text": "عدد الجلسات ٣"})["ok"] is True


def test_using_the_notice_as_pressure_is_blocked():
    out = G.no_pressure_memory("ذاكر وإلا هقول لولي أمرك")
    assert out["ok"] is False and out["hits"]


def test_normal_encouragement_passes():
    assert G.no_pressure_memory("خلّص الجلسة وهتلاقي تقدم")["ok"] is True


def test_pressure_check_needs_text():
    assert G.no_pressure_memory("")["ok"] is False


def test_activation_needs_the_limits_read():
    out = G.acknowledge_limits({"accepted": True})
    assert out["ok"] is False and out["blocked"] is True


def test_reading_without_accepting_is_not_enough():
    assert G.acknowledge_limits({"read_limits": True})["ok"] is False


def test_reading_and_accepting_activates():
    assert G.acknowledge_limits({"read_limits": True, "accepted": True})["ok"] is True


def test_one_word_stops_the_notices():
    assert G.one_word_stop("أوقف")["stopped"] is True


def test_another_word_does_not_stop():
    assert G.one_word_stop("استمر")["stopped"] is False


def test_absence_alerts_need_student_permission():
    out = G.no_absence_alerts({"absence": True})
    assert out["ok"] is False and out["blocked"] is True


def test_permitted_absence_alerts_pass():
    assert G.no_absence_alerts({"absence": True, "student_allowed": True})["ok"] is True


def test_the_bot_limits_are_listed():
    out = G.what_bot_cannot_know()
    assert out["ok"] is True and "مراقبة الهاتف" in out["cannot"]


def test_contact_data_is_blocked():
    out = G.no_contact_data({"text": "اتصل على 01012345678"})
    assert out["ok"] is False and out["phones"] == 1


def test_a_notice_without_contact_data_passes():
    assert G.no_contact_data({"text": "عدد الجلسات ٣"})["ok"] is True


def test_only_the_student_can_edit_the_limits():
    out = G.editable_limits({"by_student": False})
    assert out["ok"] is False and out["blocked"] is True


def test_a_student_edit_is_applied():
    assert G.editable_limits({"by_student": True})["applied"] is True


def test_an_edit_request_is_required():
    assert G.editable_limits({})["ok"] is False


def test_stress_status_is_blocked():
    out = G.no_stress_status({"stress_status": "قلق"})
    assert out["ok"] is False and out["blocked"] is True


def test_a_normal_notice_has_no_stress_status():
    assert G.no_stress_status({"sessions": 2})["ok"] is True


def test_sarcasm_is_blocked():
    out = G.no_sarcasm("طبعًا زي العادة مش هتعمل حاجة")
    assert out["ok"] is False and out["hits"]


def test_neutral_wording_passes_the_sarcasm_check():
    assert G.no_sarcasm("أتم ٣ جلسات من ٤")["ok"] is True


def test_the_privacy_summary_has_four_points():
    out = G.privacy_summary()
    assert out["ok"] is True and len(out["points"]) == 4
