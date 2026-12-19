from kemet_ext import exam_session as s


def test_the_warmup_shows_the_paper_shape_and_can_be_skipped():
    out = s.warmup_plan(20, 40, ["اختيار", "مقالي"])
    assert out["skip_button"] is True and out["seconds"] == 120
    assert any("20" in line for line in out["lines"])


def test_review_starts_with_the_heaviest_question():
    out = s.review_order([{"id": "q1", "weight": 2, "gap": 0.5},
                          {"id": "q2", "weight": 5, "gap": 0}])
    assert out["order"] == ["q2", "q1"]


def test_equal_weights_are_ordered_by_the_gap():
    out = s.review_order([{"id": "a", "weight": 2, "gap": 0.1},
                          {"id": "b", "weight": 2, "gap": 1.5}])
    assert out["order"] == ["b", "a"]


def test_four_skip_reasons_are_offered():
    assert len(s.skip_reasons()["reasons"]) == 4


def test_every_skipped_question_needs_a_known_reason():
    out = s.tag_skipped(["q1", "q2"], {"q1": "نقص وقت"})
    assert out["ok"] is False and out["verdict"].count("q2") == 1


def test_an_unknown_skip_reason_is_refused():
    out = s.tag_skipped(["q1"], {"q1": "زهقت"})
    assert out["ok"] is False and "سبب غير معروف" in out["verdict"]


def test_tagged_skips_pass():
    assert s.tag_skipped(["q1"], {"q1": "مفيش فكرة"})["ok"] is True


def test_the_slowest_branch_is_named():
    out = s.branch_speed([{"branch": "فقه", "seconds": 60},
                          {"branch": "نحو", "seconds": 120}])
    assert out["slowest"] == "نحو" and out["table"]["فقه"] == 60.0


def test_a_short_exam_still_gets_a_review_window():
    assert s.review_window(3600)["seconds"] == 600


def test_an_exam_under_a_minute_has_no_review_window():
    out = s.review_window(30)
    assert out["badge"] is False and "تسليم فوري" in out["verdict"]


def test_recently_edited_questions_are_listed_newest_first():
    out = s.recently_edited([{"question": 1, "at": 10}, {"question": 2, "at": 30}])
    assert out["questions"] == [2, 1]


def test_leaving_the_window_pauses_the_clock():
    out = s.pause_on_blur(45, threshold=20, pause_total=5)
    assert out["state"] == "متوقف" and out["pause_total"] == 50.0


def test_staying_active_keeps_the_clock_running():
    assert s.pause_on_blur(3)["state"] == "شغال"


def test_the_duration_estimate_uses_question_kinds():
    out = s.estimate_duration([{"kind": "اختيار"}, {"kind": "مقالي"}])
    assert out["minutes"] == 8.0


def test_an_unknown_question_kind_is_declared():
    out = s.estimate_duration([{"kind": "غريبة"}])
    assert out["unknown_kinds"] == ["غريبة"]


def test_figure_questions_get_extra_reading_time():
    out = s.image_extra_time([{"has_figure": True}, {"has_figure": True}])
    assert out["extra_seconds"] == 90 and "زمن قراءة الشكل" in out["verdict"]


def test_no_figures_means_no_extra_time():
    assert s.image_extra_time([{"has_figure": False}])["extra_seconds"] == 0


def test_the_last_thirty_seconds_show_a_countdown():
    out = s.final_countdown(25)
    assert out["show"] is True and "التسليم التلقائي" in out["verdict"]


def test_no_countdown_before_the_last_thirty_seconds():
    assert s.final_countdown(300)["show"] is False


def test_zero_time_submits_automatically():
    assert s.final_countdown(0)["auto_submit"] is True


def test_easy_first_order_keeps_original_numbers():
    out = s.display_order([{"number": 1, "difficulty": "صعب"},
                           {"number": 2, "difficulty": "سهل"}], "تصاعدي")
    assert out["numbers"] == [2, 1]


def test_an_unknown_order_mode_falls_back_to_original():
    out = s.display_order([{"number": 1}], "عشوائي")
    assert out["mode"] == "أصلي" and "غير معروف" in out["verdict"]


def test_a_slow_pace_raises_a_warning():
    out = s.pace_check([5, 5], blocks=4, total_questions=30)
    assert out["late"] is True and "متأخر" in out["verdict"]


def test_a_good_pace_does_not():
    out = s.pace_check([8, 8], blocks=4, total_questions=30)
    assert out["late"] is False


def test_the_progress_curve_shows_the_delta_from_the_average():
    out = s.progress_curve([{"score": 10, "at": "2026-01-01"},
                            {"score": 14, "at": "2026-02-01"}])
    assert out["delta"] == 2.0 and "تحسّن" in out["verdict"]


def test_a_drop_is_reported_as_a_drop():
    out = s.progress_curve([{"score": 14, "at": "2026-01-01"},
                            {"score": 10, "at": "2026-02-01"}])
    assert out["delta"] == -2.0 and "نزل" in out["verdict"]


def test_a_full_attempt_is_archived_with_per_question_time():
    out = s.archive_attempt({"id": "a1", "questions": [{"number": 1, "answer": "x",
                                                       "seconds": 60}]})
    assert out["ok"] is True and out["rows"][0]["seconds"] == 60


def test_an_empty_attempt_is_not_archived():
    assert s.archive_attempt({"id": "a1", "questions": []})["ok"] is False


def test_an_old_attempt_can_be_reopened():
    archive = s.archive_attempt({"id": "a1", "questions": [{"number": 1, "answer": "x"}]})
    assert s.open_archive(archive, "a1")["found"] is True
    assert s.open_archive(archive, "a2")["found"] is False


def test_the_review_plan_fits_the_available_time():
    out = s.filter_by_time([{"title": "درس١", "minutes": 10},
                            {"title": "درس٢", "minutes": 15}], 20)
    assert out["picked"] == ["درس١"] and out["spent"] == 10.0


def test_no_item_fits_a_tiny_window():
    out = s.filter_by_time([{"title": "درس", "minutes": 30}], 10)
    assert out["picked"] == [] and "مفيش بند" in out["verdict"]


def test_lessons_unreviewed_for_too_long_are_flagged():
    out = s.stale_lessons([{"title": "درس قديم", "last_review": "2026-01-01"},
                           {"title": "درس جديد", "last_review": "2026-12-10"}],
                          today="2026-12-13", safe_days=21)
    assert [r["lesson"] for r in out["stale"]] == ["درس قديم"]


def test_an_unknown_review_date_is_flagged_not_skipped():
    out = s.stale_lessons([{"title": "درس", "last_review": "غير معروف"}], today="2026-12-13")
    assert out["stale"][0]["why"] == "تاريخ غير معروف"


def test_a_long_lesson_is_split_into_independent_stations():
    out = s.split_lesson({"title": "الباب الأول",
                          "headings": ["مقدمة", "الأحكام", "التطبيقات"]})
    assert out["split"] is True and len(out["stations"]) == 3
    assert all(row["reviewable"] for row in out["stations"])


def test_a_short_lesson_is_not_split():
    assert s.split_lesson({"title": "درس", "headings": ["مقدمة"]})["split"] is False
