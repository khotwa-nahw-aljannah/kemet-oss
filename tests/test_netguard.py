from kemet_ext import netguard as n


def test_small_requests_are_batched_into_one_call():
    out = n.batch_requests([{"id": i, "bytes": 100} for i in range(10)], max_batch=5)
    assert out["calls"] == 2 and out["saved_calls"] == 8


def test_a_byte_cap_starts_a_new_batch():
    out = n.batch_requests([{"id": 1, "bytes": 40_000}, {"id": 2, "bytes": 40_000}],
                           max_bytes=64_000)
    assert out["calls"] == 2


def test_no_actions_means_no_batches():
    assert n.batch_requests([])["batches"] == []


def test_the_data_estimate_adds_kinds_and_counts():
    out = n.estimate_data([{"kind": "صورة", "count": 2}, {"kind": "سؤال", "count": 10}])
    assert out["kb"] == 560.0 and out["level"] == "خفيف"


def test_a_heavy_download_is_labelled_heavy():
    out = n.estimate_data([{"kind": "فيديو", "count": 7}])
    assert out["level"] == "ثقيل" and out["mb"] > 50


def test_an_unknown_kind_is_declared_and_counted():
    out = n.estimate_data([{"kind": "غريب"}])
    assert out["unknown"] == ["غريب"]


def test_two_offline_edits_of_the_same_field_conflict():
    out = n.merge_offline({"note": "أ"}, {"note": "ب"})
    assert out["ok"] is False and out["conflicts"][0]["field"] == "note"


def test_edits_of_different_fields_merge_cleanly():
    out = n.merge_offline({"a": 1}, {"b": 2})
    assert out["ok"] is True and out["merged"] == {"a": 1, "b": 2}


def test_a_conflict_can_be_resolved_towards_either_side():
    conflict = {"field": "note", "local": "أ", "remote": "ب"}
    assert n.resolve_conflict(conflict, "محلي")["value"] == "أ"
    assert n.resolve_conflict(conflict, "سحابة")["value"] == "ب"
    assert "أ" in n.resolve_conflict(conflict, "دمج")["value"]


def test_an_unknown_resolution_keeps_the_conflict_open():
    out = n.resolve_conflict({"field": "note", "local": "أ", "remote": "ب"}, "مزاج")
    assert out["value"] is None and "لسه مفتوح" in out["verdict"]


def test_a_long_reply_is_trimmed_in_data_saver_mode():
    text = ". ".join(["جملة"] * 8)
    out = n.trim_for_data_saver(text)
    assert out["trimmed"] is True and out["chars"] < len(text)


def test_a_short_reply_is_left_alone():
    out = n.trim_for_data_saver("رد قصير.")
    assert out["trimmed"] is False


def test_a_cut_through_character_limit_is_marked():
    out = n.trim_for_data_saver("ا" * 500, max_chars=100)
    assert out["chars"] == 100 and out["text"].endswith("…")


def test_offline_items_wait_in_the_queue():
    out = n.flaky_sync([{"id": "a"}, {"id": "b"}], online=False)
    assert out["sent"] == [] and out["queued"] == ["a", "b"]


def test_reconnecting_sends_the_queue_once():
    out = n.flaky_sync([{"id": "a"}, {"id": "b"}], online=True)
    assert out["sent"] == ["a", "b"] and out["duplicates"] == []


def test_already_sent_items_are_not_sent_again():
    out = n.flaky_sync([{"id": "a"}, {"id": "b"}], online=True, sent=["a"])
    assert out["sent"] == ["b"] and out["duplicates"] == ["a"]
