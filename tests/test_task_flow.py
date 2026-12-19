from kemet_ext import task_flow as F


def test_pomodoro_plan_puts_long_break_after_four_rounds():
    out = F.pomodoro_plan(25, 5, 5)
    assert out["ok"] is True
    longs = [b for b in out["blocks"] if b.get("break_min") == 15]
    assert len(longs) == 1


def test_pomodoro_plan_rejects_bad_numbers():
    assert F.pomodoro_plan(0, 5, 4)["ok"] is False
    assert F.pomodoro_plan("كذا", 5, 4)["ok"] is False


def test_exam_index_sorts_and_flags_late_start():
    out = F.exam_index([{"subject": "الفقه", "date": "2026-12-30"},
                        {"subject": "النحو", "date": "2026-12-16"}], "2026-12-14")
    assert out["ok"] is True
    assert out["exams"][0]["subject"] == "النحو"
    assert out["late_start"] == ["النحو"]


def test_exam_index_needs_valid_dates():
    assert F.exam_index([{"subject": "الفقه", "date": "بكرة"}], "2026-12-14")["ok"] is False
    assert F.exam_index([{"subject": "الفقه", "date": "2026-12-30"}], "14-12")["ok"] is False


def test_duplicate_of_matches_reworded_task():
    out = F.duplicate_of("مراجعة باب الطهارة", [{"title": "مراجعة الطهارة"}])
    assert out["duplicate"] is True and out["existing"] == "مراجعة الطهارة"


def test_duplicate_of_passes_different_task():
    out = F.duplicate_of("حل مسائل النحو", [{"title": "مراجعة باب الطهارة"}])
    assert out["duplicate"] is False


def test_cancel_target_requires_single_match():
    items = [{"title": "مراجعة الطهارة"}, {"title": "مراجعة النحو"}]
    assert F.cancel_target("مراجعة", items)["ok"] is False
    out = F.cancel_target("الطهارة", items)
    assert out["ok"] is True and out["matched"] == ["مراجعة الطهارة"]


def test_cancel_target_refuses_without_match():
    out = F.cancel_target("الفيزياء", [{"title": "مراجعة الطهارة"}])
    assert out["ok"] is False and "التخمين" in out["verdict"]


def test_restore_snapshot_keeps_existing_tasks():
    out = F.restore_snapshot([{"title": "أ"}, {"title": "ب"}], [{"title": "ب"}])
    assert out["restored"] == ["أ"] and out["already_present"] == ["ب"]


def test_restore_snapshot_needs_snapshot():
    assert F.restore_snapshot([])["ok"] is False


def test_execution_confirmed_never_claims_done_when_unconfirmed():
    out = F.execution_confirmed("إرسال التذكير", False, "الاتصال فشل")
    assert out["state"] == "مش مؤكد"
    assert "مش هقول تم" in out["verdict"]
    ok = F.execution_confirmed("إرسال التذكير", True, "رسالة رقم ١٢")
    assert ok["state"] == "منفّذ"


def test_commitments_need_evidence_id():
    assert F.commitments_from_messages([{"text": "مراجعة", "date": "2026-12-15"}])["ok"] is False
    out = F.commitments_from_messages([{"text": "مراجعة", "date": "2026-12-15",
                                        "message_id": "wamid-1"}])
    assert out["ok"] is True and out["commitments"][0]["message_id"] == "wamid-1"


def test_commitments_without_date_are_listed_not_invented():
    out = F.commitments_from_messages([{"text": "نتقابل الجمعة", "message_id": "m-1"}])
    assert out["commitments"] == [] and out["needs_date"] == ["نتقابل الجمعة"]


def test_conversation_carryover_summarises_state():
    out = F.conversation_carryover({"doing": "حل مسائل النحو", "last_step": "المسألة ٣"})
    assert out["ok"] is True and "المسألة ٣" in out["summary"]
    assert F.conversation_carryover({})["ok"] is False
