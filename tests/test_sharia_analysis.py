from kemet_ext import sharia_analysis as S


def test_qiraat_compare_requires_differences():
    assert S.qiraat_compare("حفص", "ورش", [])["ok"] is False
    out = S.qiraat_compare("حفص", "ورش", ["المد", "الإمالة"])
    assert len(out["differences"]) == 2 and "متواترة" in out["rule"]


def test_fiqh_issue_analysis_reports_missing_parts():
    out = S.fiqh_issue_analysis("حكم صلاة الجمعة")
    assert out["complete"] is False and set(out["missing"]) == {"الحكم", "الدليل", "الشروط"}


def test_fiqh_issue_analysis_complete():
    out = S.fiqh_issue_analysis("حكم صلاة الجمعة", "واجبة", "الآية", ["البلوغ"])
    assert out["complete"] is True


def test_rulings_tree_flags_orphan_branch():
    out = S.rulings_tree("الطهارة", [{"branch": "الوضوء"}, {"branch": "التيمم", "parent": "غير موجود"}])
    assert out["orphans"] == ["التيمم"]


def test_definitions_index_pending_without_source():
    out = S.definitions_index([{"term": "الاستصحاب", "definition": "استصحاب الحال"}])
    assert out["pending"] == ["الاستصحاب"]


def test_sharia_text_analysis_rejects_fake_quote():
    out = S.sharia_text_analysis("أقيموا الصلاة", [{"kind": "أمر", "quote": "صلوا"}])
    assert out["ok"] is False


def test_sharia_text_analysis_accepts_real_quote():
    out = S.sharia_text_analysis("أقيموا الصلاة", [{"kind": "أمر", "quote": "أقيموا"}])
    assert out["ok"] is True and out["tags"][0]["kind"] == "أمر"


def test_dalala_distinction_lists_meanings():
    out = S.dalala_distinction("الصلاة", ["منطوق", "عام"])
    assert len(out["meanings"]) == 2
    assert S.dalala_distinction("الصلاة", ["مجاز"])["ok"] is False


def test_issues_discussion_flags_unsupported_position():
    out = S.issues_discussion("حكم التيمم", [{"position": "جائز", "evidence": "الآية"},
                                             {"position": "غير جائز"}])
    assert out["unsupported"] == ["غير جائز"]


def test_takhrij_branches_needs_origin():
    assert S.takhrij_branches("", ["فرع"])["ok"] is False
    assert S.takhrij_branches("العلة الجامعة", ["فرع ١"])["ok"] is True


def test_issue_card_needs_core_three():
    assert S.issue_card("مسألة", "حكم")["ok"] is False
    out = S.issue_card("مسألة", "حكم", "دليل", ["شرط"], ["استثناء"])
    assert out["card"]["exceptions"] == ["استثناء"]
