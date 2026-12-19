import pytest

from kemet_ext import pipeline_guard as g


# ---- 842
def test_ink_touching_the_edge_suspends_the_question():
    out = g.edge_crop_check({"left": 0.05, "top": 0.05, "right": 0.95, "bottom": 0.95},
                            {"left": 0.002, "top": 0.1, "right": 0.99, "bottom": 0.9})
    assert out["cropped"] is True and "الشمال" in out["edges"]


def test_a_clean_margin_passes():
    out = g.edge_crop_check({"left": 0.05, "top": 0.05, "right": 0.95, "bottom": 0.95},
                            {"left": 0.1, "top": 0.1, "right": 0.9, "bottom": 0.9})
    assert out["cropped"] is False


# ---- 844
def test_each_answer_is_bound_to_its_own_question():
    out = g.assign_regions([{"text": "أ", "y": 10}, {"text": "ب", "y": 40}],
                           [{"question": 1, "top": 0, "bottom": 30},
                            {"question": 2, "top": 35, "bottom": 60}])
    assert out["ok"] is True and [a["question"] for a in out["assigned"]] == [1, 2]


def test_overlapping_question_regions_block_the_grading():
    out = g.assign_regions([{"text": "أ", "y": 40}],
                           [{"question": 1, "top": 0, "bottom": 45},
                            {"question": 2, "top": 40, "bottom": 60}])
    assert out["ok"] is False and out["overlaps"] == [(1, 2)]


# ---- 846
def test_the_extracted_text_is_snapshotted_with_its_image():
    snap = g.ocr_snapshot("img1.png", {"top": 0, "bottom": 100}, "الفاعل مرفوع")
    assert snap["image"] == "img1.png" and len(snap["sha256"]) == 64
    assert g.snapshot_matches(snap, "الفاعل مرفوع")["same"] is True


def test_text_changed_after_reading_is_caught():
    snap = g.ocr_snapshot("img1.png", {}, "الفاعل مرفوع")
    assert g.snapshot_matches(snap, "الفاعل منصوب")["same"] is False


# ---- 849
def test_a_math_symbol_lost_in_ocr_is_uncertain_not_wrong():
    out = g.math_symbols_lost(["²", "√"], "س 2")
    assert out["uncertain"] is True and out["lost"] == ["²", "√"]
    assert "مش غلط" in out["verdict"]


def test_all_symbols_present_passes():
    assert g.math_symbols_lost(["²"], "س²")["uncertain"] is False


# ---- 851
def test_grading_does_not_start_before_every_attachment_arrives():
    out = g.attachment_receipt([{"id": "a", "size": 100}, {"id": "b", "size": 50}],
                               [{"id": "a", "size": 100}])
    assert out["complete"] is False and out["missing"] == ["b"]


def test_a_truncated_upload_counts_as_missing():
    out = g.attachment_receipt([{"id": "a", "size": 100}], [{"id": "a", "size": 40}])
    assert out["truncated"] == ["a"] and out["complete"] is False


# ---- 852
def test_a_failure_resumes_from_its_own_stage():
    out = g.stage_resume([{"stage": "قراءة", "ok": True}], "تحليل")
    assert out["resume_from"] == "تحليل" and out["done"] == ["قراءة"]
    assert "مش هتتعاد" in out["verdict"]


# ---- 853
def test_a_final_label_with_missing_items_falls_back_to_partial():
    out = g.response_state("نهائية", items_done=1, items_total=3)
    assert out["state"] == "جزئية" and out["show_total"] is False


def test_a_real_final_result_shows_the_total():
    out = g.response_state("نهائية", 3, 3)
    assert out["show_total"] is True


def test_an_unknown_state_is_treated_as_partial():
    assert g.response_state("خلاص")["state"] == "جزئية"


# ---- 854
def test_a_report_missing_a_required_field_is_not_sent():
    out = g.response_complete({"attempt": "a", "score": 1, "of": 2})
    assert out["complete"] is False and "items" in out["missing"]


def test_an_unclosed_generation_is_not_sent():
    payload = {"attempt": "a", "items": [1], "score": 1, "of": 2, "curriculum": "x",
               "_raw": '{"attempt": "a"'}
    out = g.response_complete(payload)
    assert out["closed"] is False and out["complete"] is False


def test_a_complete_report_passes():
    payload = {"attempt": "a", "items": [1], "score": 1, "of": 2, "curriculum": "x"}
    assert g.response_complete(payload)["complete"] is True


# ---- 855
def test_only_missing_parts_are_resent():
    out = g.resend_missing([1, 1, 2], [1, 2, 3])
    assert out["missing"] == [3] and out["duplicates"] == [1]


def test_nothing_to_resend_when_all_arrived():
    assert g.resend_missing([1, 2, 3], [1, 2, 3])["missing"] == []


# ---- 856
def test_a_token_limit_cut_asks_only_for_the_missing_part():
    out = g.finish_reason("length", tokens=4000, limit=4000)
    assert out["cut"] is True and out["regenerate"] == "الناقص فقط"


def test_a_normal_finish_is_not_treated_as_a_cut():
    assert g.finish_reason("stop")["cut"] is False


# ---- 857
def test_a_broken_json_is_repaired_with_the_raw_text_kept():
    out = g.repair_json_keep_raw('{"attempt": "a", "score": 1,}')
    assert out["ok"] is True and out["raw"]["raw"].endswith("}")
    assert len(out["raw"]["sha256"]) == 64


def test_unrepairable_json_does_not_lose_the_answer():
    out = g.repair_json_keep_raw("مفيش JSON هنا خالص")
    assert out["raw"]["raw"] == "مفيش JSON هنا خالص"


# ---- 858
def test_a_fabricated_reference_is_rejected():
    out = g.validate_grounding({"evidence_ids": ["e1", "e9"]}, ["e1"])
    assert out["ok"] is False and out["bad_ids"] == ["e9"]


def test_a_quote_that_is_not_in_the_source_is_rejected():
    out = g.validate_grounding({"quotes": ["نص مش موجود"]}, [], ["نص المنهج الحقيقي"])
    assert out["bad_quotes"] == ["نص مش موجود"]


# ---- 859
def test_a_wrong_field_type_is_refused_before_saving():
    out = g.validate_schema({"attempt": "a", "score": "1", "of": 2, "items": []})
    assert out["ok"] is False and "score" in out["verdict"]


def test_a_valid_payload_passes_the_schema():
    assert g.validate_schema({"attempt": "a", "score": 1.5, "of": 2, "items": []})["ok"] is True


# ---- 860
def test_a_correct_state_with_a_partial_score_is_a_contradiction():
    out = g.json_consistency({"items": [{"name": "ب1", "state": "صحيحة", "score": 0.5,
                                         "max": 1, "reason": ""}]})
    assert out["ok"] is False and "الحالة صحيحة والدرجة ناقصة" in out["verdict"]


def test_a_deduction_without_a_reason_is_a_contradiction():
    out = g.json_consistency({"items": [{"name": "ب1", "state": "ناقصة", "score": 0.5,
                                         "max": 1, "reason": ""}]})
    assert any("من غير سبب" in p for p in out["problems"])


def test_consistent_items_pass():
    out = g.json_consistency({"items": [{"name": "ب1", "state": "صحيحة", "score": 1,
                                         "max": 1, "reason": ""}]})
    assert out["ok"] is True


# ---- 861
def test_a_retry_does_not_save_the_report_twice():
    store = {}
    assert g.idempotent_save(store, "t1", {"a": 1})["saved"] is True
    again = g.idempotent_save(store, "t1", {"a": 1})
    assert again["saved"] is False and again["same"] is True


def test_the_same_task_with_a_different_payload_is_refused():
    store = {}
    g.idempotent_save(store, "t1", {"a": 1})
    out = g.idempotent_save(store, "t1", {"a": 2})
    assert out["saved"] is False and out["same"] is False


# ---- 862
def test_each_stage_has_its_own_timeout():
    assert g.stage_timeout("تحليل")["timeout"] == 120
    assert g.stage_timeout("قراءة")["timeout"] == 30


def test_an_unknown_stage_has_no_timeout():
    assert g.stage_timeout("مرحلة مجهولة")["known"] is False


def test_only_the_timed_out_stage_is_retried():
    out = g.timeout_report({"تحليل": {"timed_out": True}}, "تحليل")
    assert out["retry"] == ["تحليل"]


# ---- 864
def test_a_provider_returning_an_unusable_payload_is_not_used():
    out = g.provider_usable({"payload": {"attempt": "a"}})
    assert out["usable"] is False


def test_a_healthy_provider_passes():
    out = g.provider_usable({"payload": {"attempt": "a", "score": 1, "of": 2, "items": []}})
    assert out["usable"] is True


# ---- 866
def test_a_provider_with_different_criteria_is_flagged():
    out = g.same_rubric({"p1": {"criteria": [{"name": "أ"}]}, "p2": {"criteria": []}},
                        [{"name": "أ"}])
    assert out["same"] is False and out["diffs"][0]["provider"] == "p2"


def test_the_same_rubric_everywhere_passes():
    out = g.same_rubric({"p1": {"criteria": [{"name": "أ"}]}}, [{"name": "أ"}])
    assert out["same"] is True


# ---- 867
def test_a_fallback_provider_result_is_blocked_when_consistency_fails():
    out = g.verify_alternative({}, {"اتساق": False})
    assert out["accepted"] is False and out["failed"] == ["اتساق"]


def test_a_fallback_provider_result_passes_when_consistent():
    assert g.verify_alternative({}, {"اتساق": True})["accepted"] is True


# ---- 868
def test_a_second_request_reuses_the_running_grading():
    out = g.attempt_lock({"a1": {"task": "t1"}}, "a1")
    assert out["create"] is False and out["reuse"] == {"task": "t1"}


def test_a_new_attempt_gets_its_own_lock():
    assert g.attempt_lock({}, "a2")["create"] is True


# ---- 869
def test_a_stuck_task_becomes_recoverable():
    out = g.stuck_tasks([{"attempt": "a1", "last_progress": 0}], now=1000, stale_after=300)
    assert out["recoverable"] is True and out["stuck"][0]["attempt"] == "a1"


def test_a_progressing_task_is_not_stuck():
    out = g.stuck_tasks([{"attempt": "a1", "last_progress": 990}], now=1000, stale_after=300)
    assert out["stuck"] == []


# ---- 870
def test_failed_cannot_jump_to_completed():
    assert g.transition_allowed("فاشلة", "مكتملة")["ok"] is False


def test_a_normal_transition_is_allowed():
    assert g.transition_allowed("قيد التنفيذ", "مكتملة")["ok"] is True


# ---- 871
def test_a_completed_unsent_result_is_restored_on_boot():
    out = g.restore_unfinished([{"attempt": "a1", "state": "مكتملة", "sent": False},
                                {"attempt": "a2", "state": "مكتملة", "sent": True}])
    assert out["count"] == 1 and out["pending"][0]["attempt"] == "a1"


# ---- 872
def test_a_valid_result_is_held_when_the_database_is_down():
    out = g.persist_split({"score": 2}, db_ok=False)
    assert out["stored"] is False and out["held"] == {"score": 2}


def test_a_healthy_database_stores_the_result():
    assert g.persist_split({"score": 2}, db_ok=True)["stored"] is True


# ---- 873
def test_a_result_from_an_old_rubric_version_is_invalidated():
    out = g.cache_valid("2", "3")
    assert out["valid"] is False and "بتبطل" in out["verdict"]


def test_the_same_version_stays_valid():
    assert g.cache_valid("3", "3")["valid"] is True


# ---- 874
def test_the_cache_key_includes_the_rubric_version():
    a = g.cache_key("سؤال", "إجابة", "مرجع", "1")
    b = g.cache_key("سؤال", "إجابة", "مرجع", "2")
    assert a != b and g.cache_collision(a, b)["collision"] is False


def test_identical_cases_collide_on_purpose():
    a = g.cache_key("س", "ج", "م", "1")
    assert g.cache_collision(a, g.cache_key("س", "ج", "م", "1"))["collision"] is True


# ---- 875
def test_a_partial_result_is_not_cached_as_trusted():
    out = g.cache_store({}, "k", {"state": "جزئية"})
    assert out["stored"] is False and "مؤقتة" in out["verdict"]


def test_a_final_validated_result_is_cached():
    out = g.cache_store({}, "k", {"state": "نهائية", "validated": True})
    assert out["stored"] is True


# ---- 877
def test_an_appeal_recomputes_only_its_item():
    out = g.appeal_scope({"items": [{"id": "i1", "score": 1, "new_score": 2},
                                    {"id": "i2", "score": 2}], "score": 3}, "i1")
    assert out["recompute"] == ["i1"] and out["frozen"] == ["i2"]
    assert out["score_after"] == 4.0


def test_an_appeal_on_an_unknown_item_is_reported():
    assert g.appeal_scope({"items": []}, "i9")["found"] is False
