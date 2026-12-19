from kemet_ext import cost_control as C


def test_free_tier_monitor_warns_at_80():
    out = C.free_tier_monitor(85, 100)
    assert out["warning"] is True and out["exhausted"] is False
    assert C.free_tier_monitor(100, 100)["exhausted"] is True


def test_free_tier_rejects_bad_cap():
    assert C.free_tier_monitor(1, 0)["ok"] is False


def test_economy_mode_drops_more_when_strict():
    assert len(C.economy_mode("قاسي")["dropped"]) > len(C.economy_mode("اقتصادي")["dropped"])
    assert C.economy_mode("عادي")["dropped"] == []
    assert C.economy_mode("غريب")["ok"] is False


def test_priority_queue_orders_by_weight():
    out = C.priority_queue([{"name": "أ", "weight": 1}, {"name": "ب", "weight": 5}])
    assert out["order"][0]["job"] == "ب"


def test_fair_use_cap_blocks_over():
    assert C.fair_use_cap(12, 10)["allowed"] is False
    assert C.fair_use_cap(8, 10)["remaining"] == 2.0


def test_image_compression_needed_only_above_target():
    assert C.image_compression(2, 0.5)["compress"] is True
    assert C.image_compression(0.3, 0.5)["compress"] is False


def test_old_data_cleanup_proposes_only():
    out = C.old_data_cleanup([{"name": "قديم", "date": "2026-01-01"}], 90, "2026-12-14")
    assert out["candidates"] == ["قديم"] and "مفيش حذف" in out["rule"]


def test_compress_before_store_saves():
    out = C.compress_before_store(300, 3)
    assert out["after_kb"] == 100.0 and out["saved_kb"] == 200.0


def test_file_conversation_split_moves_attachments():
    out = C.file_conversation_split(["أ.pdf", "ب.pdf"], 1)
    assert out["in_chat"] == ["أ.pdf"] and out["in_files"] == ["ب.pdf"]


def test_memory_quota_full():
    assert C.memory_quota(10, 10)["full"] is True
    assert C.memory_quota(5, 10)["full"] is False


def test_context_compression_ratio():
    out = C.context_compression(1000, 400)
    assert out["compress"] is True and out["drop_ratio"] == 0.6
    assert C.context_compression(300, 400)["compress"] is False


def test_batch_operations_splits():
    out = C.batch_operations(list("abcdefghijkl"), 5)
    assert out["count"] == 3


def test_multi_age_cache_marks_stale():
    out = C.multi_age_cache([{"kind": "صورة", "age_seconds": 100, "ttl_seconds": 50},
                             {"kind": "نص", "age_seconds": 10, "ttl_seconds": 50}])
    assert out["stale"] == ["صورة"]


def test_dedupe_processing_removes_repeats():
    out = C.dedupe_processing([{"key": "a"}, {"key": "a"}, {"key": "b"}])
    assert out["unique"] == 2 and out["duplicates"] == ["a"]


def test_cancel_abandoned_jobs():
    out = C.cancel_abandoned([{"name": "قديمة", "idle_minutes": 30}], 10)
    assert out["cancelled"] == ["قديمة"]


def test_peak_distribution_finds_lightest():
    out = C.peak_distribution([{"period": "صباح", "load": 90}, {"period": "ليل", "load": 10}])
    assert out["lightest"] == "ليل"


def test_understandable_queue_shows_position():
    out = C.understandable_queue(3, 12)
    assert "رقم 3" in out["verdict"] or "3" in out["verdict"]
    assert C.understandable_queue(0, 5)["ok"] is False


def test_audio_compression():
    assert C.audio_compression(2, 0.3)["compress"] is True


def test_search_fallback_uses_local_bank():
    out = C.search_fallback(False, True)
    assert out["source"] == "بنك محلي"
    assert C.search_fallback(False, False)["source"] is None


def test_external_attempt_cap():
    assert C.external_attempt_cap(3, 3)["exceeded"] is True
    assert C.external_attempt_cap(1, 3)["exceeded"] is False


def test_dependency_monitor_flags_down_and_slow():
    out = C.dependency_monitor([{"name": "أ", "down": True},
                                {"name": "ب", "latency_ms": 3000},
                                {"name": "ج", "latency_ms": 100}])
    assert out["problems"] == ["أ", "ب"]


def test_multi_vendor_fallback_orders_usable():
    out = C.multi_vendor_fallback([{"name": "أ", "healthy": False},
                                   {"name": "ب"}])
    assert out["order"] == ["ب"]


def test_light_reading_mode_drops_media():
    assert "الصور" in C.light_reading_mode(True)["dropped"]


def test_conversation_size_cap_summarises():
    out = C.conversation_size_cap(list(range(250)), 200)
    assert out["over"] is True and out["summarise"] == 50
    assert C.conversation_size_cap([], 5)["ok"] is False


def test_session_cleanup_closes_idle():
    out = C.session_cleanup([{"id": "s1", "idle_hours": 30}], 24)
    assert out["closed"] == ["s1"]


def test_storage_limit_guard_blocks_at_95():
    assert C.storage_limit_guard(96, 100)["blocked"] is True
    assert C.storage_limit_guard(50, 100)["warning"] is False


def test_congestion_predict_flags_rising():
    assert C.congestion_predict([1, 2, 3])["rising"] is True
    assert C.congestion_predict([1, 2])["ok"] is False


def test_job_cost_cap_blocks_over_budget():
    assert C.job_cost_cap(10, 5)["allowed"] is False
    assert C.job_cost_cap(4, 5)["allowed"] is True
