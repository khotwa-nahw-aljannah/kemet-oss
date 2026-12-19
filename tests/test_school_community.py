from kemet_ext import school_community as C


def test_parent_gate_closed_without_consent():
    out = C.parent_gate(False, ["المهام"])
    assert out["open"] is False and "موافقة" in out["verdict"]


def test_parent_gate_limits_weekly_reports():
    out = C.parent_gate(True, ["المهام", "المواعيد"], 2)
    assert out["open"] is True and out["reports_per_week"] == 2
    assert C.parent_gate(True, [])["ok"] is False


def test_weekly_report_only_shared_indicators():
    out = C.weekly_family_report([{"name": "الحضور", "value": "منتظم", "shared": True},
                                  {"name": "الدرجات", "value": "ضعيف", "shared": False}],
                                 consent=True)
    assert len(out["report"]) == 1


def test_weekly_report_refused_without_consent():
    out = C.weekly_family_report([{"name": "الحضور", "shared": True}], consent=False)
    assert out["sent"] is False


def test_share_results_needs_recipient_and_fields():
    assert C.share_results(True, "", ["الدرجات"])["ok"] is False
    assert C.share_results(True, "ولي الأمر", [])["ok"] is False
    assert C.share_results(False, "ولي الأمر", ["الدرجات"])["shared"] is False
    assert C.share_results(True, "ولي الأمر", ["الدرجات"])["revocable"] is True


def test_achievement_notice_requires_consent():
    assert C.achievement_notice("أتممت الجزء", False)["sent"] is False
    out = C.achievement_notice("أتممت الجزء", True)
    assert "أتممت الجزء" in out["message"]


def test_family_support_guide_known_and_unknown():
    out = C.family_support_guide("فهم")
    assert out["ok"] is True and out["questions"]
    assert C.family_support_guide("طقس")["ok"] is False


def test_absence_report_lists_makeup():
    out = C.absence_report(["2026-12-01"], ["درس ١", "درس ٢"])
    assert out["makeup"] == ["درس ١", "درس ٢"]
    assert C.absence_report([], [])["ok"] is False


def test_family_meeting_plan_has_agenda_and_no_forced_decision():
    out = C.family_meeting_plan(["الخطة", "الوقت"])
    assert out["total_minutes"] == 10 and out["agreements"] == []
    assert "مفروض" in out["rule"]


def test_teacher_message_is_specific_and_polite():
    out = C.teacher_message("الطهارة", "الفرق بين الفرض والسنة", "الأستاذ أحمد")
    assert "الفرق بين الفرض والسنة" in out["message"]
    assert out["message"].startswith("السلام عليكم")


def test_teacher_notes_append():
    out = C.teacher_notes("راجع صفحة ١٢", "الفقه", "الطهارة")
    assert out["count"] == 1 and out["notes"][0]["subject"] == "الفقه"
    assert C.teacher_notes("")["ok"] is False


def test_file_intake_classifies_by_subject():
    out = C.file_intake("مذكرة.pdf", "النحو", "2026-12-14")
    assert out["folder"] == "النحو/2026-12-14"
    assert C.file_intake("ملف.pdf")["ok"] is False
    assert C.file_intake("ملف.pdf", "النحو", "14/12")["ok"] is False


def test_lesson_log_links_homework():
    out = C.lesson_log("الحصة ٣", ["نقطة ١", "نقطة ٢"], "واجب ص ٢٠")
    assert out["homework"] == "واجب ص ٢٠" and len(out["points"]) == 2


def test_class_space_pins_only_existing_files():
    out = C.class_space("النحو", ["أ.pdf", "ب.pdf"], ["ب.pdf", "ج.pdf"])
    assert out["pinned"] == ["ب.pdf"]


def test_pulse_survey_reports_unclear_share():
    out = C.pulse_survey("واضح؟", ["مش واضح", "واضح"])
    assert out["percent"] == 50
    assert C.pulse_survey("واضح؟", [])["ok"] is False


def test_assignment_plan_extracts_requirements_without_solving():
    out = C.assignment_plan("اكتب بحثًا. الموعد 2026-12-20. بخط اليد")
    assert len(out["requirements"]) == 3 and out["dates"] == ["2026-12-20"]
    assert "بس" in out["rule"]


def test_makeup_sessions_stay_open_until_done():
    out = C.makeup_sessions(["حصة ١", "حصة ٢"], ["حصة ١"])
    assert out["open"] == ["حصة ٢"] and out["done"] == ["حصة ١"]


def test_student_explanations_need_subject_and_topic():
    assert C.student_explanations([{"text": "شرح"}])["ok"] is False
    out = C.student_explanations([{"text": "شرح", "subject": "النحو", "topic": "الإعراب"}])
    assert out["ok"] is True


def test_group_session_validates_date_and_topic():
    assert C.group_session("14/12", "النحو")["ok"] is False
    assert C.group_session("2026-12-14", "")["ok"] is False
    out = C.group_session("2026-12-14", "النحو", ["أحمد", "سارة"])
    assert len(out["attendees"]) == 2


def test_split_project_assigns_every_part_and_records_owner():
    out = C.split_project(["مقدمة", "متن", "خاتمة"], ["أحمد", "سارة"])
    assert len(out["plan"]) == 3
    assert {p["owner"] for p in out["plan"]} == {"أحمد", "سارة"}
    assert "مجهود" in out["rule"]


def test_merge_team_work_orders_sections_and_flags_missing():
    out = C.merge_team_work([{"section": "متن", "content": "..."},
                             {"section": "مقدمة", "content": "..."}])
    assert out["merged"][0]["section"] == "مقدمة"
    assert out["missing_sections"] == ["خاتمة"]


def test_team_agreement_requires_owner():
    assert C.team_agreement([{"decision": "نقسم البحث"}])["ok"] is False
    out = C.team_agreement([{"decision": "نقسم البحث", "owner": "أحمد"}])
    assert out["decisions"][0]["owner"] == "أحمد"


def test_peer_review_requires_mutual_consent_and_respect():
    assert C.peer_review(["وضوح"], ["ملاحظة"])["shared"] is False
    assert C.peer_review([], ["ملاحظة"], both_consented=True)["ok"] is False
    bad = C.peer_review(["وضوح"], ["شرحك فاشل"], both_consented=True)
    assert bad["ok"] is False and bad["rude"]
    ok = C.peer_review(["وضوح"], ["وضّح الفقرة الثانية"], both_consented=True)
    assert ok["ok"] is True


def test_class_glossary_tracks_pending_approval():
    out = C.class_glossary([{"term": "المبتدأ", "definition": "المرفوع أولًا",
                             "reviewed": True},
                            {"term": "الخبر"}])
    assert out["pending"] == ["الخبر"]


def test_group_question_summarises_reviewed_attempts_only():
    out = C.group_question("ما إعراب؟", [{"attempt": "مبتدأ", "reviewed": True},
                                         {"attempt": "خبر"}])
    assert out["summary"] == ["مبتدأ"]


def test_balanced_groups_assigns_roles():
    out = C.balanced_groups(["أحمد", "سارة", "علي"], ["النحو", "الفقه"])
    assert {g["role"] for g in out["groups"]} == {"قائد", "مقرر", "سؤال"}


def test_book_exchange_reports_availability():
    out = C.book_exchange([{"title": "المغني", "owner": "أحمد", "available": True},
                           {"title": "شرح ابن عقيل", "available": False}])
    assert out["available"] == ["المغني"]
    assert out["unknown_holder"] == ["شرح ابن عقيل"]
