from kemet_ext import app_behaviour as B


def test_the_position_is_saved_locally():
    out = B.save_position("q-12", 4, 120)
    assert out["storage"] == "محلي" and out["line"] == 4


def test_saving_a_position_needs_a_question_id():
    assert B.save_position("")["ok"] is False


def test_a_negative_position_is_refused():
    assert B.save_position("q-1", -1)["ok"] is False


def test_a_saved_position_resumes_directly():
    out = B.resume_position({"question": "q-12", "line": 4, "scroll": 120})
    assert out["direct"] is True and out["resume_at"]["line"] == 4


def test_resuming_without_a_saved_position_is_refused():
    assert B.resume_position({})["ok"] is False


def test_a_photo_batch_is_numbered_and_ordered():
    out = B.photo_batch([{"number": "١", "photo": "a.jpg"}, {"number": "٢", "photo": "b.jpg"}])
    assert out["count"] == 2 and out["ordered"] is True


def test_duplicate_question_numbers_in_a_batch_are_flagged():
    out = B.photo_batch([{"number": "١"}, {"number": "١"}])
    assert out["duplicates"] == ["١"]


def test_a_photo_batch_needs_images():
    assert B.photo_batch([])["ok"] is False


def test_a_focused_text_message_carries_no_attachments():
    out = B.focused_text("ما إعراب كلمة؟", ["المعطيات: جملة"])
    assert out["attach_files"] is False and out["words"] < 60


def test_a_very_long_text_message_is_flagged():
    out = B.focused_text(" ".join(["كلمة"] * 80))
    assert out["long"] is True


def test_a_text_message_needs_the_question():
    assert B.focused_text("")["ok"] is False


def test_the_shared_device_command_turns_the_mode_on():
    out = B.shared_device_mode("/shared on")
    assert out["active"] is True and out["summary_only"] is True
    assert out["hide_names_grades_errors"] is True


def test_the_shared_device_command_turns_the_mode_off():
    out = B.shared_device_mode("/shared off", True)
    assert out["active"] is False


def test_an_unknown_shared_device_command_is_refused():
    assert B.shared_device_mode("/shared maybe")["ok"] is False


def test_a_minor_profile_keeps_only_the_study_identifier():
    out = B.minor_profile({"student_id": "S1", "nickname": "أحمد", "phone": "010"})
    assert out["accepted"] == {"student_id": "S1", "nickname": "أحمد"}
    assert out["rejected"] == ["phone"] and out["not_persisted"] == ["phone"]


def test_a_minor_profile_warns_when_extra_data_arrives():
    out = B.minor_profile({"grade": "٣ث", "address": "..."})
    assert out["warn"] is True


def test_a_minor_profile_needs_fields():
    assert B.minor_profile({})["ok"] is False


def test_a_sensitive_note_is_excluded_from_export():
    out = B.export_allowed(["خاص", "دراسي"])
    assert out["export"] is False and out["excluded_from_reports"] == ["خاص"]


def test_an_ordinary_note_can_be_exported():
    out = B.export_allowed(["دراسي"])
    assert out["export"] is True
