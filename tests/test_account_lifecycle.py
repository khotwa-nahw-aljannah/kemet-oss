from kemet_ext import account_lifecycle as A


def test_identity_transition_timeline():
    out = A.identity_transition([{"phone": "0100", "since": "2025-01-01"},
                                 {"phone": "0101", "since": "2026-01-01"}])
    assert out["ok"] is True and len(out["timeline"]) == 2
    assert out["timeline"][0]["phone"] == "0100"
    dup = A.identity_transition([{"phone": "0100", "since": "2025-01-01"},
                                 {"phone": "0100", "since": "2026-01-01"}])
    assert dup["ok"] is False and dup["duplicate"] == ["0100"]
    assert A.identity_transition([])["ok"] is False


def test_student_data_export_bundle():
    out = A.student_data_export({"درجات": [1], "ملفات": []}, "stu-1")
    assert out["ok"] is True and out["empty"] == ["ملفات"]
    assert A.student_data_export({}, "stu-1")["ok"] is False


def test_suspend_keeps_data():
    out = A.suspend_account({"id": "stu-1", "name": "أحمد"})
    assert out["deleted"] is False and out["status"] == "مجمّد"
    assert A.suspend_account({})["ok"] is False


def test_wait_fairness():
    assert A.wait_fairness([10, 12, 11])["pass"] is True
    assert A.wait_fairness([5, 60])["pass"] is False
    assert A.wait_fairness([-1])["ok"] is False


def test_grade_transition_carries_and_resets():
    out = A.grade_transition({"id": "stu-1", "grade_level": "٢", "grade_exam": "قديم"},
                             "٣", carry_settings=["grade_level"])
    assert out["grade"] == "٣" and out["reset"] == ["grade_exam"]
    assert A.grade_transition({"id": "s"}, "")["ok"] is False


def test_org_settings_template():
    out = A.org_settings_template({"اللغة": "ar", "الوقت": "١٠"}, "org-1")
    assert out["ok"] is True and "اللغة" in out["template"]
    assert A.org_settings_template({}, "org-1")["ok"] is False


def test_storage_growth_flags_spike():
    assert A.storage_growth(1024 * 1024, 30)["pass"] is True
    assert A.storage_growth(300 * 1024 * 1024, 30)["pass"] is False
    assert A.storage_growth(100, 0)["ok"] is False


def test_inactive_student():
    assert A.inactive_student(120)["inactive"] is True
    assert A.inactive_student(10)["inactive"] is False
    assert A.inactive_student("كثير")["ok"] is False


def test_single_item_restore():
    snap = [{"id": "a", "v": 1}, {"id": "b", "v": 2}]
    out = A.single_item_restore("b", snap)
    assert out["found"] is True and out["item"]["v"] == 2
    assert A.single_item_restore("z", snap)["found"] is False
    assert A.single_item_restore("a", [])["ok"] is False


def test_preference_conflict():
    assert A.preference_conflict(["ar", "ar"])["conflict"] is False
    out = A.preference_conflict(["ar", "en"])
    assert out["conflict"] is True and out["values"] == ["ar", "en"]


def test_profile_change_log_needs_reason():
    out = A.profile_change_log({"name": "أ"}, {"name": "ب"})
    assert out["ok"] is False and out["changes"]["name"]["إلى"] == "ب"
    ok = A.profile_change_log({"name": "أ"}, {"name": "ب"}, "طلب ولي الأمر")
    assert ok["ok"] is True and ok["reason"] == "طلب ولي الأمر"
    assert A.profile_change_log({"a": 1}, {"a": 1})["ok"] is True


def test_session_close_releases_holds():
    s = {"id": "s1", "holds": ["db", "cache"]}
    assert A.session_close(s, released=["db", "cache"])["ok"] is True
    assert A.session_close(s, released=["db"])["stuck"] == ["cache"]
    assert A.session_close({})["ok"] is False


def test_concurrent_sessions_count():
    out = A.concurrent_sessions([{"account": "a"}, {"account": "a"}, {"account": "b"}])
    assert out["active"] == {"a": 2, "b": 1} and out["max"] == 2
    assert A.concurrent_sessions([])["ok"] is False


def test_language_sync_drift():
    assert A.language_sync({"app": "ar", "web": "ar"}, "ar")["ok"] is True
    assert A.language_sync({"app": "ar", "web": "en"}, "ar")["drifted"] == ["web"]
    assert A.language_sync({}, "ar")["ok"] is False


def test_incomplete_signup():
    out = A.incomplete_signup(["رقم", "اسم"], ["رقم", "اسم", "صف"])
    assert out["complete"] is False and out["missing"] == ["صف"]
    assert A.incomplete_signup(["رقم"], ["رقم"])["complete"] is True


def test_data_freshness():
    assert A.data_freshness(100, 110, 30)["stale"] is False
    assert A.data_freshness(0, 100, 30)["stale"] is True
    assert A.data_freshness(200, 100)["ok"] is False


def test_incident_notice_matches_status():
    out = A.incident_notice("عطل", "الرفع")
    assert "عطل" in out["notice"] and "الرفع" in out["notice"]
    assert A.incident_notice("حاجة غريبة")["ok"] is False
    assert "وقت" in A.incident_notice("عطل")["rule"]


def test_fix_decision_log():
    assert A.fix_decision_log("inc-1", [])["repeat"] is False
    out = A.fix_decision_log("inc-1", [{"decision": "إعادة تشغيل"}])
    assert out["repeat"] is True and out["last"] == "إعادة تشغيل"
    assert A.fix_decision_log("", [])["ok"] is False
