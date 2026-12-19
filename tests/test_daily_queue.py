from kemet_ext import daily_queue as Q


def test_the_daily_cap_keeps_the_most_needed_items():
    out = Q.daily_cap([{"title": "أ", "need": 3}, {"title": "ب", "need": 9},
                       {"title": "ج", "need": 6}], 2)
    assert out["today"] == ["ب", "ج"] and out["postponed"] == ["أ"]


def test_a_cap_must_be_positive():
    assert Q.daily_cap([{"title": "أ", "need": 1}], 0)["ok"] is False


def test_the_queue_needs_due_items():
    assert Q.daily_cap([], 3)["ok"] is False


def test_a_task_has_a_clear_output():
    out = Q.task_unit("مراجعة الطهارة", "استرجاع تعريف الوضوء")
    assert out["complete_only_after_attempt"] is True


def test_a_task_needs_its_output():
    assert Q.task_unit("مراجعة", "")["ok"] is False


def test_what_do_i_review_now_returns_the_first_task():
    out = Q.next_task([{"title": "استرجاع تعريف الوضوء", "question": "ما تعريف الوضوء؟",
                        "minutes": 4}])
    assert out["task"] == "استرجاع تعريف الوضوء" and out["record_button"] is True


def test_an_empty_queue_has_no_next_task():
    assert Q.next_task([])["ok"] is False


def test_skipping_offers_a_shorter_alternative():
    out = Q.skip_task({"title": "مراجعة طويلة", "minutes": 30}, "مش فاضي",
                      [{"title": "مراجعة قصيرة", "minutes": 5}])
    assert out["alternative"]["title"] == "مراجعة قصيرة" and out["postponed_kept"] is True


def test_a_skip_without_alternative_keeps_the_task():
    out = Q.skip_task({"title": "مراجعة", "minutes": 10}, "", [])
    assert out["alternative"] is None and out["postponed_kept"] is True


def test_a_skip_needs_a_task():
    assert Q.skip_task({}, "سبب", [])["ok"] is False


def test_a_short_gap_fits_only_a_short_task():
    out = Q.fit_free_minutes([{"title": "طويلة", "minutes": 20},
                              {"title": "قصيرة", "minutes": 3, "overhead": 2}], 6)
    assert out["task"] == "قصيرة" and out["total_with_correction"] == 5


def test_no_task_fits_a_very_short_gap():
    assert Q.fit_free_minutes([{"title": "طويلة", "minutes": 20}], 5)["ok"] is False


def test_a_free_gap_must_be_positive():
    assert Q.fit_free_minutes([{"title": "أ", "minutes": 2}], 0)["ok"] is False


def test_parts_of_one_lesson_are_gathered_in_one_card():
    out = Q.dedupe_by_lesson([{"lesson": "الطهارة", "part": "الوضوء"},
                              {"lesson": "الطهارة", "part": "الغسل"}])
    assert len(out["cards"]) == 1 and len(out["cards"][0]["parts"]) == 2


def test_duplicates_of_the_same_part_are_removed():
    out = Q.dedupe_by_lesson([{"lesson": "الطهارة", "part": "الوضوء"},
                              {"lesson": "الطهارة", "part": "الوضوء"}])
    assert out["cards"][0]["parts"] == ["الوضوء"]


def test_deduping_needs_items():
    assert Q.dedupe_by_lesson([])["ok"] is False


def test_a_dominant_subject_over_the_limit_is_flagged():
    out = Q.balance_subjects([{"subject": "فقه", "title": f"ع{i}"} for i in range(4)]
                             + [{"subject": "نحو", "title": "ع"}], 0.5)
    assert out["over_limit"] is True and out["dominant"] == "فقه"


def test_a_balanced_list_passes():
    out = Q.balance_subjects([{"subject": "فقه", "title": "أ"},
                              {"subject": "نحو", "title": "ب"}], 0.6)
    assert out["over_limit"] is False


def test_critical_items_are_exempt_from_the_share():
    out = Q.balance_subjects([{"subject": "فقه", "title": "حرج", "critical": True},
                              {"subject": "فقه", "title": "عادي"}], 0.5)
    assert out["critical_exempt"] == ["حرج"]


def test_an_invalid_share_is_refused():
    assert Q.balance_subjects([{"subject": "فقه", "title": "أ"}], 1.5)["ok"] is False


def test_the_backlog_is_rebuilt_after_absence():
    out = Q.rebuild_after_absence([{"title": "أ", "risk": 2}, {"title": "ب", "risk": 9},
                                   {"title": "ج", "risk": 5}], 2)
    assert out["today"] == ["ب", "ج"] and out["gradual"] == ["أ"]
    assert out["backlog_size"] == 3


def test_an_empty_backlog_needs_no_rebuild():
    assert Q.rebuild_after_absence([])["ok"] is False


def test_an_invalid_risk_is_refused():
    assert Q.rebuild_after_absence([{"title": "أ", "risk": "عالي"}])["ok"] is False
