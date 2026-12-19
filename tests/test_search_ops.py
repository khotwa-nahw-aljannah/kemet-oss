from kemet_ext import search_ops as O


def test_query_variants_converts_dialect():
    out = O.query_variants("عايز أعرف ازاي أحسب الزكاة")
    assert out["ok"] is True
    assert any("أريد" in v for v in out["variants"])
    assert "عايز" in out["dialect_words"]


def test_query_variants_single_for_formal():
    out = O.query_variants("كيف أحسب الزكاة")
    assert len(out["variants"]) == 1 and out["dialect_words"] == []


def test_dead_links_separates_dead_and_unknown():
    out = O.dead_links([{"url": "https://a", "status": 200},
                        {"url": "https://b", "status": 404},
                        {"url": "https://c"}])
    assert out["ok"] == ["https://a"]
    assert out["dead"][0]["status"] == 404
    assert out["unknown"] == ["https://c"]


def test_page_answer_returns_relevant_sentences_only():
    text = "الزكاة ركن من أركان الإسلام. شروط الزكاة النصاب والحول. الطقس اليوم معتدل."
    out = O.page_answer(text, "ما شروط الزكاة؟", 1)
    assert out["found"] is True and "النصاب" in out["answer"]


def test_page_answer_says_when_absent():
    out = O.page_answer("الطقس معتدل.", "ما شروط الزكاة؟")
    assert out["found"] is False


def test_refresh_schedule_flags_stale_source():
    out = O.refresh_schedule("قاعدة المناهج", "2026-01-01", 30, "2026-12-14")
    assert out["stale"] is True
    assert O.refresh_schedule("قاعدة", "2026-12-01", 30, "2026-12-14")["stale"] is False


def test_same_question_detects_rephrase():
    assert O.same_question("ما شروط صحة الصلاة", "شروط صحة الصلاة ما هي")["same"] is True
    assert O.same_question("ما شروط الصلاة", "اذكر أنواع الزكاة")["same"] is False


def test_preference_memory_needs_style_level_subjects():
    assert O.preference_memory({"style": "عامية"})["ok"] is False
    out = O.preference_memory({"style": "عامية", "level": "ثانوي", "subjects": ["فقه"]})
    assert out["ok"] is True


def test_compact_context_keeps_recent_within_budget():
    out = O.compact_context(["أ" * 500, "ب" * 500, "ج" * 500], 600)
    assert out["kept"][-1] == "ج" * 500 and out["dropped"] >= 1


def test_compact_context_validates_budget():
    assert O.compact_context([], 1000)["ok"] is False
    assert O.compact_context(["نص"], 10)["ok"] is False


def test_trim_repeated_removes_duplicates():
    out = O.trim_repeated(["كن موجزًا", "كن موجزًا", "اذكر المصدر"])
    assert out["kept"] == ["كن موجزًا", "اذكر المصدر"]
    assert out["chars_saved"] > 0


def test_incident_monitor_flags_breaches():
    out = O.incident_monitor([{"name": "أخطاء 5xx", "value": 12, "limit": 5},
                              {"name": "زمن", "value": 100, "limit": 300}])
    assert out["breaches"] == ["أخطاء 5xx"]


def test_latency_breakdown_names_slowest_stage():
    out = O.latency_breakdown([{"stage": "شبكة", "ms": 100}, {"stage": "نموذج", "ms": 900}])
    assert out["slowest"]["stage"] == "نموذج" and out["share"] == 90


def test_queue_pressure_splits_accepted_and_waiting():
    out = O.queue_pressure(30, 20)
    assert out["accepted"] == 20 and out["waiting"] == 10
    assert O.queue_pressure(5, 0)["ok"] is False


def test_feedback_backlog_turns_notes_into_items():
    out = O.feedback_backlog([{"text": "الشرح طويل", "kind": "شرح"}])
    assert out["items"][0]["status"] == "جديد"
    assert O.feedback_backlog([])["ok"] is False


def test_dashboard_summary_requires_three_metrics():
    assert O.dashboard_summary({"content": 1})["ok"] is False
    out = O.dashboard_summary({"content": 10, "requests": 5, "incidents": 0})
    assert out["ok"] is True


def test_improvement_measure_needs_real_gain():
    assert O.improvement_measure(60, 68)["improved"] is True
    assert O.improvement_measure(60, 62)["improved"] is False
    assert O.improvement_measure(120, 50)["ok"] is False
