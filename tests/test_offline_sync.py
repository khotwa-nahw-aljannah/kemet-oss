from kemet_ext import offline_sync as O


def test_export_compact():
    out = O.export_bank_compact(["س١", "س٢"])
    assert out["count"] == 2 and out["lines"][0] == "1. س١"
    assert O.export_bank_compact(["س١"], formatted=True)["ok"] is False
    assert O.export_bank_compact([])["ok"] is False


def test_prefetch_and_filter():
    assert O.schedule_prefetch(23)["at"] == "23:00"
    assert O.schedule_prefetch(25)["ok"] is False
    assert O.difficulty_filter("متوسط", "متوسط")["ok"] is True
    assert O.difficulty_filter("سهل", "صعب")["ok"] is False
    assert O.difficulty_filter("غامض", "سهل")["ok"] is False


def test_evidence_and_solved():
    assert O.include_evidence({"q": 1}, ["دليل"])["ok"] is True
    assert O.include_evidence({"q": 1}, [])["ok"] is False
    assert O.exclude_solved(["س١", "س٢"], ["س١"])["keep"] == ["س٢"]
    assert O.exclude_solved(["س١"], ["س١"])["excluded"] == 1


def test_order_uploads():
    rows = [{"id": "ب", "solved_at": 2}, {"id": "أ", "solved_at": 1}]
    assert O.order_uploads_by_time(rows)["order"] == ["أ", "ب"]
    assert O.order_uploads_by_time([{"id": "أ"}])["ok"] is False
    assert O.order_uploads_by_time([])["ok"] is False


def test_merge_and_cleanup():
    out = O.merge_schedule_changes([{"id": "1"}, {"id": "2"}], [{"id": "1"}])
    assert out["changed"] == 1 and out["only_local"] == 1
    assert O.merge_schedule_changes([], [])["ok"] is False
    assert O.cleanup_temp([])["cleaned"] is True
    assert O.cleanup_temp(["x"])["ok"] is False


def test_deferred_grades():
    assert O.sync_deferred_grades([{"score": 5}])["count"] == 1
    assert O.sync_deferred_grades([{"score": None}])["ok"] is False
    assert O.sync_deferred_grades([])["count"] == 0


def test_related_and_network():
    assert O.related_questions_after_sync("ق١", [{"rule": "ق١"}])["ok"] is True
    assert O.related_questions_after_sync("ق٢", [{"rule": "ق١"}])["ok"] is False
    assert O.network_switch_safe(True, True)["safe"] is False
    assert O.network_switch_safe(True, False)["safe"] is True
    assert O.network_switch_safe(False, True)["safe"] is True


def test_priority_updates_and_pause():
    out = O.priority_updates([{"lesson": "ب", "days_until": 5}, {"lesson": "أ", "days_until": 1}])
    assert out["order"] == ["أ", "ب"]
    assert O.priority_updates([])["ok"] is False
    assert O.pause_sync(True)["paused"] is True
    assert O.pause_sync(False, urgent_use=True)["paused"] is True
    assert O.pause_sync(False)["paused"] is False


def test_notify_and_prefer_complete():
    out = O.notify_schedule_changes([{"lesson": "نحو", "from": "١", "to": "٢"}])
    assert out["count"] == 1 and "نحو" in out["lines"][0]
    assert O.notify_schedule_changes([])["count"] == 0
    versions = [{"id": "أ", "text": "قصير"}, {"id": "ب", "text": "نص أطول بكتير"}]
    assert O.prefer_complete(versions)["chosen"] == "ب"
    assert O.prefer_complete([{"id": "أ", "text": "x"}])["ok"] is False


def test_protect_long_note():
    out = O.protect_long_note({"text": "شرح طويل جدا"}, {"text": "قصير"})
    assert out["kept"].startswith("شرح")
    assert O.protect_long_note({}, {})["ok"] is False


def test_priority_conflict_and_similar():
    out = O.resolve_priority_conflict({"lesson": "أ", "days_until": 3}, {"lesson": "ب", "days_until": 1})
    assert out["first"] == "ب"
    assert O.resolve_priority_conflict({}, {})["ok"] is False
    assert O.apply_to_similar("دمج", ["س١", "س٢"])["applied"] == 2
    assert O.apply_to_similar("دمج", [])["applied"] == 0
    assert O.apply_to_similar("", [])["ok"] is False


def test_merge_notes_and_defer():
    assert O.merge_conflict_notes("أ", "ب")["merged"] == "أ | ب"
    assert O.merge_conflict_notes("أ", "أ")["merged"] == "أ"
    assert O.merge_conflict_notes("", "ب")["ok"] is False
    assert O.defer_non_urgent({"urgent": False}, True)["deferred"] is True
    assert O.defer_non_urgent({"urgent": True}, True)["deferred"] is False
    assert O.defer_non_urgent({}, True)["ok"] is False


def test_protect_corrected():
    out = O.protect_corrected({"corrected": True, "text": "مصححة"}, {"text": "أحدث"})
    assert out["blocked"] is True
    assert O.protect_corrected({"corrected": False}, {"text": "أحدث"})["blocked"] is False
    assert O.protect_corrected({}, {})["ok"] is False


def test_connection_state_and_diff():
    assert O.match_connection_state("ضعيف")["show_now"] is False
    assert O.match_connection_state("قوي")["show_now"] is True
    assert O.match_connection_state("مقطوع")["ok"] is False
    assert O.highlight_final_diff("أ", "ب")["same"] is False
    assert O.highlight_final_diff("أ", "أ")["same"] is True


def test_backup_and_register():
    assert O.backup_before_resolve("نص")["restorable"] is True
    assert O.backup_before_resolve("")["ok"] is False
    assert O.register_difference("فصحى", "عامية")["conflict"] is False
    assert O.register_difference("نفس", "نفس")["conflict"] is False


def test_batch_and_default():
    out = O.batch_conflicts([{"lesson": "نحو", "item": "١"}, {"lesson": "نحو", "item": "٢"}])
    assert len(out["batches"]["نحو"]) == 2
    assert O.batch_conflicts([])["batches"] == {}
    assert O.safe_default(True)["applied"] is True
    assert O.safe_default(False)["applied"] is False
    assert O.safe_default(True, "")["ok"] is False


def test_data_saving():
    assert O.dedupe_prompts(["قائمة"], "قائمة")["repeat"] is True
    assert O.dedupe_prompts(["قائمة"], "طلب جديد")["repeat"] is False
    assert O.batch_requests(["أ", "ب"])["saved"] == 1
    assert O.batch_requests([])["ok"] is False
    out = O.savings_comparison(1000, 400)
    assert out["percent"] == 60
    assert O.savings_comparison(100, 200)["ok"] is False
    assert O.light_text_alternative("ملف كبير")["light"] is True
    assert O.light_text_alternative("سؤال", heavy=False)["light"] is False


def test_counter_and_repeat():
    assert O.reset_counter(True, 500)["used"] == 0
    assert O.reset_counter(False, 500)["used"] == 500
    assert O.avoid_repeat_explanation("قاعدة", ["قاعدة"])["repeat"] is True
    assert O.avoid_repeat_explanation("قاعدة", [])["repeat"] is False


def test_device_limits():
    assert O.avoid_heavy_visuals("ضعيف")["avoid_visuals"] is True
    assert O.avoid_heavy_visuals("قوي")["avoid_visuals"] is False
    assert O.avoid_heavy_visuals("قديم")["ok"] is False
    assert O.split_messages(["أ", "ب"])["parts"] == 2
    assert O.split_messages(["أ"], delay_seconds=0)["ok"] is False
    assert O.reminder_throttle(5, 1)["ok"] is False
    assert O.reminder_throttle(1, 4)["ok"] is True
    assert O.session_question_limit(10)["ok"] is True
    assert O.session_question_limit(40)["ok"] is False


def test_light_text_and_summary():
    assert O.light_text_for_complex_rule("قاعدة", 2)["ok"] is True
    assert O.light_text_for_complex_rule("قاعدة", 9)["ok"] is False
    assert O.symbols_in_lists(["قصير"])["numbered"] == ["1. قصير"]
    assert O.symbols_in_lists([" ".join(["كلمة"] * 10)])["ok"] is False
    assert O.symbols_in_lists([])["ok"] is False
    assert O.one_line_summary("جلسة مذاكرة طويلة جدا")["summary"]
