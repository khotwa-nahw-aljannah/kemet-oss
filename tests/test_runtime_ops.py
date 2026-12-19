from kemet_ext import runtime_ops as R


def test_text_emergency_lists_text_channels():
    out = R.text_emergency(["نص", "صوت"])
    assert out["usable"] == ["نص"]
    assert R.text_emergency(["صوت"])["usable"] == []


def test_deferred_images_waits_offline():
    out = R.deferred_images(["a.jpg"], offline=True)
    assert out["deferred"] == ["a.jpg"] and out["now"] == []


def test_log_reduction_drops_debug():
    out = R.log_reduction(["info", "debug", "error"])
    assert out["dropped"] == ["debug"] and "error" in out["keep"]


def test_static_replies_count():
    out = R.static_replies({"غياب": "أعتذر"})
    assert out["count"] == 1
    assert R.static_replies({})["ok"] is False


def test_shared_results_blocks_personal():
    out = R.shared_results({"student_name": "أحمد", "score": 90})
    assert out["shareable"] is False and "student_name" in out["personal_fields"]
    assert R.shared_results({"topic": "الطهارة"})["shareable"] is True


def test_worker_rotation_splits_load():
    out = R.worker_rotation(["w1", "w2"], 10)
    assert out["per_worker"] == 5.0


def test_gradual_growth_steps():
    out = R.gradual_growth(100, 200, 50)
    assert out["steps"] >= 2 and out["next_step"] == 150.0
    assert R.gradual_growth(200, 100)["steps"] == 0


def test_fair_memory_share():
    out = R.fair_memory_share(["a", "b"], 100)
    assert out["per_user"] == 50.0


def test_local_tool_library_offline():
    out = R.local_tool_library([{"name": "حاسبة", "local": True}, {"name": "بحث"}], True)
    assert out["usable"] == ["حاسبة"]
    assert len(R.local_tool_library([{"name": "بحث"}], False)["usable"]) == 1


def test_local_model_memory_fit():
    assert R.local_model_memory(4000, 3000)["fits"] is True
    assert R.local_model_memory(1000, 3000)["fits"] is False


def test_service_tiers_limits():
    assert R.service_tiers("مجاني")["limits"]["images"] is False
    assert R.service_tiers("غريب")["ok"] is False


def test_batched_messages():
    out = R.batched_messages(list("abcdef"), 5)
    assert out["count"] == 2


def test_compress_replies_merges():
    out = R.compress_replies(["أ", "ب"], 400)
    assert "|" in out["reply"]
    assert R.compress_replies(["كلمة " * 200], 100)["trimmed"] is True


def test_media_cache_repeat():
    assert R.media_cache(["صورة"], 3)["cache"] is True
    assert R.media_cache(["صورة"], 1)["cache"] is False


def test_query_thrift_dedupes():
    out = R.query_thrift(["a", "a", "b"])
    assert out["before"] == 3 and out["after"] == 2


def test_batched_reads():
    out = R.batched_reads(list(range(25)), 10)
    assert out["batches"] == 3


def test_connection_savings():
    assert R.connection_savings(True, 10)["saved_connections"] == 9
    assert R.connection_savings(False, 10)["saved_connections"] == 0


def test_static_assets_count():
    assert R.static_assets(["logo.png"])["count"] == 1


def test_heavy_task_separation():
    out = R.heavy_task_separation([{"name": "تقليل صورة", "seconds": 30},
                                   {"name": "رد", "seconds": 1}])
    assert out["heavy"] == ["تقليل صورة"] and out["light"] == ["رد"]


def test_silent_maintenance_requires_no_users():
    assert R.silent_maintenance("٣ الفجر", 0)["safe"] is True
    assert R.silent_maintenance("٣ الفجر", 5)["safe"] is False


def test_recovery_plan_validates():
    assert R.recovery_plan("2026-12-14", 24)["rpo_hours"] == 24.0
    assert R.recovery_plan("14/12")["ok"] is False
    assert R.recovery_plan("2026-12-14", 0)["ok"] is False


def test_selective_restore_prioritises_critical():
    out = R.selective_restore(["أ", "ب", "ج"], ["ب"])
    assert out["first"] == ["ب"] and out["then"] == ["أ", "ج"]


def test_hundredfold_test_target():
    out = R.hundredfold_test(10, 100)
    assert out["target"] == 1000.0
    assert R.hundredfold_test(1, 100)["needs_sharding"] is False
