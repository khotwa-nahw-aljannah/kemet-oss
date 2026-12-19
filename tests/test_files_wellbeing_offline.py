from kemet_ext import files_wellbeing_offline as F


def test_pdf_quality_flags_bad_pages():
    out = F.pdf_quality([{"page": 1}, {"page": 2, "blurry": True}])
    assert out["bad_pages"] == [2]
    assert F.pdf_quality([])["ok"] is False


def test_page_orientation_lists_rotated():
    out = F.page_orientation([{"page": 1, "rotated": True}, {"page": 2}])
    assert out["rotated"] == [1]


def test_split_long_image_parts():
    assert F.split_long_image(7000, 3000)["parts"] == 3
    assert F.split_long_image(2000, 3000)["parts"] == 1
    assert F.split_long_image(0)["ok"] is False


def test_merge_pages_detects_missing():
    out = F.merge_pages([1, 3], 3)
    assert out["missing"] == [2]
    assert F.merge_pages([], 3)["ok"] is False


def test_compare_versions_reports_diff():
    out = F.compare_versions("الطهارة شرط", "الطهارة شرط للصلاة")
    assert "للصلاة" in out["added"] and out["same"] is False


def test_file_index_requires_subject():
    assert F.file_index([{"name": "ملف.pdf"}])["ok"] is False
    out = F.file_index([{"name": "أ.pdf", "subject": "النحو"}])
    assert out["by_subject"] == {"النحو": 1}


def test_duplicate_files_by_name_and_size():
    out = F.duplicate_files([{"name": "a.pdf", "size": 10}, {"name": "a.pdf", "size": 10}])
    assert len(out["duplicates"]) == 1 and len(out["unique"]) == 1


def test_study_gallery_groups():
    out = F.study_gallery([{"subject": "النحو", "lesson": "الإعراب"},
                           {"subject": "النحو", "lesson": "البناء"}])
    assert out["gallery"]["النحو"] == ["الإعراب", "البناء"]


def test_fatigue_index_advises_rest():
    assert F.fatigue_index(["صداع", "نوم قليل", "تركيز ضعيف"])["advice"].startswith("راحة")
    assert F.fatigue_index([])["ok"] is False


def test_mood_log_tracks_last():
    out = F.mood_log([{"date": "2026-12-13", "mood": "مرتاح"},
                      {"date": "2026-12-14", "mood": "متوسط"}])
    assert out["last"] == "متوسط"
    assert F.mood_log([{"date": "2026-12-14", "mood": "مبسوط"}])["ok"] is False


def test_sleep_plan_computes_bedtime():
    out = F.sleep_plan_for_study("09:00", 120, 7)
    assert out["wake"] == "07:00" and out["bed"] == "00:00"
    assert F.sleep_plan_for_study("9")["ok"] is False


def test_overload_detector_flags_excess():
    out = F.overload_detector([{"name": "أ", "minutes": 120}], 1)
    assert out["overloaded"] is True and out["excess"] == 60
    assert F.overload_detector([], 1)["ok"] is False


def test_return_to_study_gradual():
    out = F.return_to_study(20, "الطهارة")
    assert "تدريجية" in out["rule"] and out["plan"]
    assert F.return_to_study(-1)["ok"] is False


def test_help_request_routes_to_right_person():
    assert F.help_request("مش فاهم شرح المنهج")["ask"] == "المدرس"
    assert F.help_request("عندي ضغط وقلق")["ask"] == "الأهل"
    assert F.help_request("")["ok"] is False


def test_offline_mode_lists_what_works():
    assert F.offline_mode(True)["on"] is True
    assert F.offline_mode(False)["on"] is False


def test_emergency_pack_has_core_items():
    out = F.emergency_pack(["ملخص إضافي"])
    assert "دفتر أخطاء" in out["pack"]


def test_weak_phone_ui_compact_below_480():
    assert F.weak_phone_ui(360)["compact"] is True
    assert F.weak_phone_ui(900)["compact"] is False
    assert F.weak_phone_ui(100)["ok"] is False


def test_resumable_upload_parts():
    out = F.resumable_upload(5, 1)
    assert out["parts"] == 5
    assert F.resumable_upload(0, 1)["ok"] is False


def test_sms_fallback_trims():
    out = F.sms_fallback("كلمة " * 60, 160)
    assert out["trimmed"] is True and len(out["text"]) <= 160


def test_announcements_reader_flags_urgent():
    out = F.announcements_reader([{"text": "تسليم الواجب غدًا"},
                                  {"text": "رحلة بعد أسبوع"}])
    assert len(out["urgent"]) == 1
    assert F.announcements_reader([])["ok"] is False
