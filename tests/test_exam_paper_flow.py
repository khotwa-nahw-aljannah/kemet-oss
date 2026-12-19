from kemet_ext import exam_paper_flow as P


def test_half_time_alert_fires_on_open_question():
    out = P.half_time_alert("السؤال الثاني", 10, 6)
    assert out["alert"] is True and "انتقل" in out["verdict"]


def test_half_time_alert_quiet_when_answered_or_early():
    assert P.half_time_alert("السؤال", 10, 6, answered=True)["alert"] is False
    assert P.half_time_alert("السؤال", 10, 2)["alert"] is False


def test_half_time_alert_validates_numbers():
    assert P.half_time_alert("س", 0, 1)["ok"] is False
    assert P.half_time_alert("س", "عشرة", 1)["ok"] is False


def test_save_drafts_keeps_partial_answers():
    out = P.save_drafts([{"question_id": "q1", "text": "الحكم"}], time_up=True)
    assert out["ok"] is True and out["saved"][0]["partial"] is True
    assert "ضياع" in out["rule"]


def test_save_drafts_needs_answers():
    assert P.save_drafts([])["ok"] is False


def test_change_frequency_flags_shaky_questions():
    out = P.change_frequency([{"question_id": "q1", "changes": 3},
                              {"question_id": "q2", "changes": 0}])
    assert out["shaky"] == ["q1"]


def test_change_frequency_validates_count():
    assert P.change_frequency([{"question_id": "q1", "changes": "كتير"}])["ok"] is False


def test_round_structure_puts_easiest_first():
    out = P.round_structure(["س١", "س٢", "س٣", "س٤", "س٥", "س٦"], 3)
    assert out["ok"] is True and out["plan"][0]["goal"] == "الأسهل أولًا"
    assert sum(len(r["questions"]) for r in out["plan"]) == 6


def test_round_structure_rejects_bad_rounds():
    assert P.round_structure(["س١"], 1)["ok"] is False
    assert P.round_structure([], 3)["ok"] is False


def test_exam_summary_names_next_focus():
    out = P.exam_summary(["النحو"], ["البلاغة", "الفقه"])
    assert out["next_focus"] == "البلاغة"
    assert P.exam_summary([], [])["ok"] is False


def test_schedule_error_review_spaces_dates():
    out = P.schedule_error_review(["سؤال ٣"], (1, 3, 7))
    assert out["ok"] is True and out["plan"][0]["review_in_days"] == [1, 3, 7]
    assert P.schedule_error_review([], (1,))["ok"] is False


def test_confirm_submit_blocks_early_manual_submit():
    out = P.confirm_submit(8, 10)
    assert out["submitted"] is False and out["needs_confirm"] is True
    assert P.confirm_submit(8, 10, confirmed=True)["submitted"] is True


def test_confirm_submit_auto_submits_when_time_up():
    out = P.confirm_submit(8, 10, time_up=True)
    assert out["submitted"] is True and out["left"] == 2


def test_side_by_side_reports_missing_words():
    out = P.side_by_side("الطهارة شرط", "الطهارة شرط لصحة الصلاة")
    assert out["ok"] is True and "لصحة" in out["missing"]


def test_side_by_side_needs_both_sides():
    assert P.side_by_side("", "نموذج")["ok"] is False


def test_time_error_cause_separates_time_from_ignorance():
    out = P.time_error_cause("وقت")
    assert out["kind"] == "ضيق وقت"
    assert "توزيع" in out["rule"]
    assert P.time_error_cause("مزاج")["ok"] is False


def test_doubtful_only_filters_flagged():
    out = P.doubtful_only([{"question_id": "q1", "unsure": True},
                           {"question_id": "q2", "unsure": False}])
    assert out["doubtful"] == ["q1"]
