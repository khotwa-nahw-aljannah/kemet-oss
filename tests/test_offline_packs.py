from kemet_ext import offline_packs as O

QS = [{"n": 1, "subject": "فقه", "chapter": "العبادات", "branch": "شافعي", "text": "اذكر فرائض الوضوء", "marks": 2},
      {"n": 2, "subject": "فقه", "chapter": "العبادات", "branch": "شافعي", "text": "ما شروط الصلاة", "marks": 5},
      {"n": 3, "subject": "نحو", "chapter": "المرفوعات", "branch": "شافعي", "text": "ما أنواع الفاعل", "marks": 1}]


def test_a_pack_holds_one_subject_only():
    out = O.pack_for_subject("فقه", QS)
    assert out["ok"] is True and out["count"] == 2 and out["excluded"] == 1


def test_a_pack_without_a_subject_is_refused():
    assert O.pack_for_subject("", QS)["ok"] is False


def test_a_subject_without_questions_is_refused():
    assert O.pack_for_subject("توحيد", QS)["ok"] is False


def test_a_pack_reports_its_size():
    out = O.pack_for_subject("فقه", QS)
    assert out["size_kb"] > 0


def test_the_cap_splits_the_content():
    items = [{"text": "س" * 500} for _ in range(6)]
    out = O.cap_size(items, 1.0)
    assert out["ok"] is True and out["count"] > 1
    assert all(b["size_kb"] <= 1.0 for b in out["batches"])


def test_an_item_bigger_than_the_cap_is_refused():
    assert O.cap_size([{"text": "س" * 5000}], 1.0)["ok"] is False


def test_a_zero_cap_is_refused():
    assert O.cap_size([{"text": "س"}], 0)["ok"] is False


def test_the_preview_reports_count_and_size():
    out = O.estimate_pack(QS)
    assert out["ok"] is True and out["count"] == 3 and out["preview_only"] is True


def test_the_preview_can_use_a_per_question_estimate():
    out = O.estimate_pack(QS, bytes_per_question=1024)
    assert out["size_kb"] == 3.0


def test_an_empty_pack_has_no_preview():
    assert O.estimate_pack([])["ok"] is False


def test_download_needs_the_preview():
    assert O.confirm_download({}, True)["ok"] is False


def test_download_can_be_cancelled_after_the_preview():
    preview = O.estimate_pack(QS)
    out = O.confirm_download(preview, accepted=False)
    assert out["ok"] is True and out["started"] is False


def test_download_over_the_cap_is_stopped():
    preview = O.estimate_pack(QS, bytes_per_question=4096)
    assert O.confirm_download(preview, True, cap_kb=1.0)["ok"] is False


def test_download_within_the_cap_starts():
    preview = O.estimate_pack(QS, bytes_per_question=100)
    out = O.confirm_download(preview, True, cap_kb=10.0)
    assert out["started"] is True


def test_a_chapter_pack_takes_only_that_chapter():
    out = O.pack_for_chapter("العبادات", "شافعي", QS)
    assert out["ok"] is True and out["count"] == 2


def test_a_chapter_pack_can_be_narrowed_by_branch():
    assert O.pack_for_chapter("العبادات", "حنفي", QS)["ok"] is False


def test_a_chapter_is_required():
    assert O.pack_for_chapter("", "", QS)["ok"] is False


def test_answers_are_attached_under_each_question():
    out = O.with_answers([{"text": "س", "answer": "ج"}])
    assert out["ok"] is True and out["items"][0]["answer"] == "ج"


def test_a_question_without_an_answer_is_reported():
    out = O.with_answers([{"text": "س", "answer": ""}])
    assert out["ok"] is False and len(out["missing_answers"]) == 1


def test_no_questions_means_no_answer_pack():
    assert O.with_answers([])["ok"] is False


def test_a_pack_splits_into_numbered_parts():
    out = O.split_parts([{"text": f"س{i}"} for i in range(6)], 3)
    assert out["ok"] is True and [p["part"] for p in out["parts"]] == [1, 2, 3]
    assert all(p["of"] == 3 for p in out["parts"])


def test_parts_are_equal_in_count():
    out = O.split_parts([{"text": f"س{i}"} for i in range(6)], 2)
    assert [len(p["items"]) for p in out["parts"]] == [3, 3]


def test_one_part_is_not_a_split():
    assert O.split_parts([{"text": "س"}], 1)["ok"] is False


def test_more_parts_than_items_is_refused():
    assert O.split_parts([{"text": "س"}], 3)["ok"] is False


def test_the_quick_review_takes_the_heaviest_questions():
    out = O.quick_review_pack(QS, limit=1)
    assert out["ok"] is True and out["items"][0]["n"] == 2


def test_the_quick_review_pack_stays_light():
    out = O.quick_review_pack(QS, limit=2)
    assert out["count"] == 2 and out["size_kb"] > 0


def test_an_empty_quick_review_fails():
    assert O.quick_review_pack([])["ok"] is False


def test_the_exact_count_is_respected():
    out = O.exact_count(QS, 2)
    assert out["ok"] is True and out["count"] == 2


def test_asking_for_more_than_the_bank_has_fails():
    out = O.exact_count(QS, 10)
    assert out["ok"] is False and out["count"] == 3


def test_a_zero_count_is_refused():
    assert O.exact_count(QS, 0)["ok"] is False


def test_the_mistakes_pack_takes_only_wrong_answers():
    hist = [{"n": 1, "wrong": True, "subject": "فقه"}, {"n": 2, "wrong": False, "subject": "فقه"}]
    out = O.mistakes_pack(hist)
    assert out["ok"] is True and out["count"] == 1


def test_the_mistakes_pack_can_be_narrowed_to_a_subject():
    hist = [{"n": 1, "wrong": True, "subject": "فقه"}, {"n": 2, "wrong": True, "subject": "نحو"}]
    assert O.mistakes_pack(hist, subject="نحو")["count"] == 1


def test_no_mistakes_means_no_pack():
    assert O.mistakes_pack([{"n": 1, "wrong": False}])["ok"] is False


def test_an_incremental_update_sends_only_the_new_items():
    old = [{"text": "س١", "answer": "ج١"}]
    out = O.incremental_update(old, [{"text": "س١", "answer": "ج١"}, {"text": "س٢", "answer": "ج٢"}])
    assert out["ok"] is True and out["count"] == 1 and out["items"][0]["text"] == "س٢"


def test_an_unchanged_pack_needs_no_download():
    old = [{"text": "س١", "answer": "ج١"}]
    out = O.incremental_update(old, [{"text": "س١", "answer": "ج١"}])
    assert out["count"] == 0 and "مفيش جديد" in out["verdict"]


def test_an_update_without_an_old_pack_is_a_full_download():
    assert O.incremental_update([], [{"text": "س"}])["ok"] is False


def test_answers_upload_in_small_batches():
    out = O.upload_batches([{"id": i} for i in range(7)], 3)
    assert out["ok"] is True and out["count"] == 3


def test_the_next_batch_waits_for_confirmation():
    out = O.upload_batches([{"id": 1}], 3)
    assert "تأكيد" in out["rule"]


def test_no_answers_means_no_upload():
    assert O.upload_batches([])["ok"] is False


def test_a_zero_batch_size_is_refused():
    assert O.upload_batches([{"id": 1}], 0)["ok"] is False


def test_only_urgent_changes_for_recent_lessons_are_sent():
    changes = [{"lesson": "الوضوء", "urgent": True}, {"lesson": "الزكاة", "urgent": True}]
    out = O.urgent_updates(changes, ["الوضوء"])
    assert out["ok"] is True and out["count"] == 1


def test_urgent_changes_come_first():
    changes = [{"lesson": "الوضوء", "urgent": False}, {"lesson": "الوضوء", "urgent": True}]
    out = O.urgent_updates(changes, ["الوضوء"])
    assert out["items"][0]["urgent"] is True


def test_no_recent_lessons_means_no_filtering():
    assert O.urgent_updates([{"lesson": "الوضوء"}], [])["ok"] is False


def test_no_matching_changes_is_an_empty_but_valid_answer():
    out = O.urgent_updates([{"lesson": "الزكاة"}], ["الوضوء"])
    assert out["ok"] is True and out["count"] == 0


def test_every_uploaded_item_gets_a_reference():
    out = O.receipts([{"id": 1, "answer": "أ"}, {"id": 2, "answer": "ب"}])
    assert out["ok"] is True and len({r["ref"] for r in out["receipts"]}) == 2


def test_receipts_are_stable_for_the_same_item():
    a = O.receipts([{"id": 1, "answer": "أ"}])["receipts"][0]["ref"]
    b = O.receipts([{"id": 1, "answer": "أ"}])["receipts"][0]["ref"]
    assert a == b


def test_no_uploads_means_no_receipts():
    assert O.receipts([])["ok"] is False


def test_a_draft_without_a_receipt_is_not_cleared():
    out = O.verify_receipts([{"id": 1}], [1, 2])
    assert out["ok"] is False and out["missing"] == ["2"]


def test_a_fully_receipted_draft_can_be_cleared():
    assert O.verify_receipts([{"id": 1}, {"id": 2}], [1, 2])["ok"] is True


def test_progress_data_is_synced_first():
    out = O.sync_order([{"kind": "attachment"}, {"kind": "progress"}, {"kind": "grades"}])
    assert out["order"][0]["kind"] in ("progress", "grades")


def test_an_order_without_progress_is_refused():
    assert O.sync_order([{"kind": "attachment"}])["ok"] is False


def test_an_empty_sync_order_fails():
    assert O.sync_order([])["ok"] is False


def test_heavy_items_wait_for_wifi_on_mobile_data():
    items = [{"text": "س" * 300000}, {"text": "س"}]
    out = O.defer_heavy(items, on_wifi=False)
    assert out["ok"] is True and len(out["deferred"]) == 1 and out["deferred_kb"] > 0


def test_on_wifi_everything_downloads():
    items = [{"text": "س" * 300000}]
    out = O.defer_heavy(items, on_wifi=True)
    assert out["deferred"] == [] and len(out["now"]) == 1


def test_no_heavy_items_on_mobile_data_is_fine():
    out = O.defer_heavy([{"text": "س"}], on_wifi=False)
    assert out["deferred"] == [] and "مفيش عناصر ثقيلة" in out["verdict"]


def test_an_empty_item_list_fails():
    assert O.defer_heavy([], on_wifi=False)["ok"] is False
