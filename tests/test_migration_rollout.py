from kemet_ext import migration_rollout as M


def test_conflicting_copies_are_refused():
    out = M.source_of_truth("settings", [{"store": "a", "value": 1}, {"store": "b", "value": 2}])
    assert out["ok"] is False and out["conflict"] is True


def test_identical_copies_need_one_authoritative_source():
    out = M.source_of_truth("settings", [{"store": "a", "value": 1}, {"store": "b", "value": 1}])
    assert out["ok"] is False and "مصدر حقيقة" in out["verdict"]


def test_one_authoritative_source_is_chosen():
    out = M.source_of_truth("settings", [{"store": "a", "value": 1},
                                         {"store": "b", "value": 1, "authoritative": True}])
    assert out["ok"] is True and out["source"] == "b"


def test_no_copies_fails():
    assert M.source_of_truth("settings", [])["ok"] is False


def test_a_global_change_without_review_is_blocked():
    out = M.shared_config_guard({"scope": "عام"})
    assert out["ok"] is False and out["blocked"] is True


def test_a_reviewed_global_change_passes():
    assert M.shared_config_guard({"scope": "عام", "reviewed": True})["ok"] is True


def test_a_cohort_change_needs_a_rollout_percent():
    assert M.shared_config_guard({"scope": "فئة"})["ok"] is False


def test_a_student_scoped_change_passes():
    assert M.shared_config_guard({"scope": "طالب"})["ok"] is True


def test_an_unknown_scope_is_refused():
    assert M.shared_config_guard({"scope": "كل حاجة"})["ok"] is False


def test_a_supported_record_version_passes():
    assert M.version_compat(2, 3, [1, 2])["ok"] is True


def test_an_unsupported_record_version_is_blocked():
    out = M.version_compat(9, 3, [1, 2])
    assert out["ok"] is False and out["blocked"] is True


def test_code_older_than_data_is_refused():
    assert M.version_compat(3, 2, [3])["ok"] is False


def test_no_supported_versions_fails():
    assert M.version_compat(1, 1, [])["ok"] is False


def test_a_legacy_account_maps_to_a_real_identity():
    out = M.legacy_account_map({"id": 7}, {"student_id": "stu-1"})
    assert out["ok"] is True and out["mapping"] == {"7": "stu-1"}


def test_a_legacy_account_cannot_map_to_a_placeholder():
    out = M.legacy_account_map({"id": 7}, {"student_id": "default"})
    assert out["ok"] is False and out["blocked"] is True


def test_the_mapping_needs_both_accounts():
    assert M.legacy_account_map({}, {"student_id": "stu-1"})["ok"] is False


def test_an_unchanged_migration_passes():
    out = M.compare_before_after([{"key": "a", "value": 1}], [{"key": "a", "value": 1}])
    assert out["ok"] is True


def test_a_changed_value_is_caught():
    out = M.compare_before_after([{"key": "a", "value": 1}], [{"key": "a", "value": 2}])
    assert out["ok"] is False and out["changed"] == ["a"]


def test_a_lost_key_is_caught():
    out = M.compare_before_after([{"key": "a", "value": 1}], [])
    assert out["ok"] is False and out["lost"] == ["a"]


def test_an_ignored_key_is_not_counted():
    out = M.compare_before_after([{"key": "a", "value": 1}, {"key": "t", "value": 1}],
                                 [{"key": "a", "value": 1}, {"key": "t", "value": 9}], ignore=["t"])
    assert out["ok"] is True


def test_a_comparison_needs_before_data():
    assert M.compare_before_after([], [])["ok"] is False


def test_an_orphan_memory_stops_the_migration():
    out = M.memory_migration([{"text": "أ"}, {"text": "ب", "owner": "stu-1"}])
    assert out["ok"] is False and out["orphan"] == 1


def test_owned_memories_migrate():
    assert M.memory_migration([{"text": "أ", "owner": "stu-1"}])["ok"] is True


def test_no_memories_fails():
    assert M.memory_migration([])["ok"] is False


def test_a_file_without_an_owner_stops_the_migration():
    out = M.files_migration([{"path": "/a", "owner": "stu-1"}, {"path": "/b"}])
    assert out["ok"] is False and out["bad"] == 1


def test_owned_files_migrate():
    assert M.files_migration([{"path": "/a", "owner": "s"}])["ok"] is True


def test_a_task_of_a_deleted_owner_is_cancelled():
    out = M.background_tasks_migration([{"owner_state": "deleted"}, {"owner_state": "active"}], 0)
    assert len(out["cancelled"]) == 1 and len(out["keep"]) == 1


def test_a_task_whose_time_passed_is_cancelled():
    out = M.background_tasks_migration([{"owner_state": "active", "run_at": 5}], now=10)
    assert len(out["cancelled"]) == 1


def test_no_tasks_fails():
    assert M.background_tasks_migration([], 0)["ok"] is False


def test_legacy_cache_entries_block_the_run():
    out = M.cache_migration([{"schema": "single_user"}])
    assert out["ok"] is False and out["legacy"] == 1


def test_new_schema_cache_entries_pass():
    assert M.cache_migration([{"schema": "multi_user"}])["ok"] is True


def test_a_cache_entry_without_a_schema_is_treated_as_legacy():
    assert M.cache_migration([{}])["ok"] is False


def test_a_log_without_an_owner_blocks_the_migration():
    out = M.logs_migration([{"owner": "s"}, {}])
    assert out["ok"] is False and out["lost"] == 1


def test_owned_logs_migrate():
    assert M.logs_migration([{"owner": "s"}])["ok"] is True
