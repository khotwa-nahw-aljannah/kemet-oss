from kemet_ext import notes_linking as N


def test_a_note_is_linked_to_a_question():
    out = N.link_note_to_question({"text": "ملاحظة"}, {"id": 7})
    assert out["ok"] is True and out["question"] == 7


def test_a_note_link_needs_both_parts():
    assert N.link_note_to_question({"text": "ملاحظة"}, {})["ok"] is False


def test_an_empty_note_cannot_be_linked():
    assert N.link_note_to_question({"text": ""}, {"id": 1})["ok"] is False


def test_a_question_image_is_linked_to_its_solution():
    out = N.link_question_to_solution({"id": "q1"}, {"id": "s1"})
    assert out["ok"] is True and out["pair"] == {"q1": "s1"}


def test_the_same_image_cannot_be_question_and_solution():
    assert N.link_question_to_solution({"id": "x"}, {"id": "x"})["ok"] is False


def test_linking_images_needs_ids():
    assert N.link_question_to_solution({}, {"id": "s1"})["ok"] is False


def test_a_note_is_linked_to_a_subtopic():
    out = N.link_note_to_subtopic({"text": "ملاحظة"}, "شروط الوضوء")
    assert out["ok"] is True and out["subtopic"] == "شروط الوضوء"


def test_a_subtopic_is_required():
    assert N.link_note_to_subtopic({"text": "ملاحظة"}, "")["ok"] is False


def test_orphan_notes_are_detected():
    out = N.detect_orphan_notes([{"page_id": "p9"}], [{"id": "p1"}])
    assert out["ok"] is False and out["orphans"] == 1


def test_linked_notes_pass():
    assert N.detect_orphan_notes([{"page_id": "p1"}], [{"id": "p1"}])["ok"] is True


def test_orphan_check_needs_notes():
    assert N.detect_orphan_notes([], [])["ok"] is False


def test_a_paragraph_gets_a_stable_id():
    a = N.stable_paragraph_id(1, 2, "الوضوء شرط")["paragraph_id"]
    b = N.stable_paragraph_id(1, 2, "الوضوء شرط")["paragraph_id"]
    assert a == b and len(a) == 12


def test_a_different_paragraph_gets_a_different_id():
    a = N.stable_paragraph_id(1, 1, "نص أول")["paragraph_id"]
    b = N.stable_paragraph_id(1, 2, "نص تاني")["paragraph_id"]
    assert a != b


def test_a_paragraph_id_needs_page_and_text():
    assert N.stable_paragraph_id(None, 1, "نص")["ok"] is False


def test_a_new_page_version_keeps_the_links():
    out = N.page_versions({"id": "v1", "version": 1}, {"id": "v2"})
    assert out["ok"] is True and out["version"] == 2 and out["keep_links"] is True


def test_page_versions_need_ids():
    assert N.page_versions({"id": ""}, {"id": "v2"})["ok"] is False


def test_a_note_method_is_tagged():
    assert N.tag_note_method({"method": "بأسلوبي"})["method"] == "بأسلوبي"


def test_an_unknown_note_method_is_refused():
    assert N.tag_note_method({"method": "نقل صوتي"})["ok"] is False


def test_a_student_comment_does_not_change_the_text():
    out = N.student_comment({"id": "img1"}, "ركّز على الشرط")
    assert out["ok"] is True and out["text_modified"] is False


def test_a_comment_needs_content():
    assert N.student_comment({"id": "img1"}, "")["ok"] is False


def test_notebooks_are_separated_by_subject():
    out = N.separate_notebooks([{"subject": "فقه", "page": 1},
                                {"subject": "نحو", "page": 1}])
    assert out["ok"] is True and len(out["notebooks"]) == 2


def test_notebook_separation_needs_subjects():
    assert N.separate_notebooks([])["ok"] is False


def test_notebook_contents_are_listed():
    out = N.notebook_contents({"pages": [3, 1, 2]})
    assert out["contents"] == [1, 2, 3] and out["count"] == 3


def test_an_empty_notebook_is_valid():
    out = N.notebook_contents({"pages": []})
    assert out["ok"] is True and out["count"] == 0


def test_notebook_contents_need_a_notebook():
    assert N.notebook_contents({})["ok"] is False


def test_out_of_order_pages_are_caught():
    out = N.detect_out_of_order([{"number": 1}, {"number": 3}, {"number": 2}])
    assert out["ok"] is False and out["misplaced_at"]


def test_ordered_pages_pass():
    assert N.detect_out_of_order([{"number": 1}, {"number": 2}])["ok"] is True


def test_order_check_needs_two_pages():
    assert N.detect_out_of_order([{"number": 1}])["ok"] is False


def test_an_index_page_is_detected():
    out = N.detect_index_page("فهرس\nالباب الأول ........ 3\nالباب التاني ........ 20")
    assert out["is_index"] is True


def test_a_normal_page_is_not_an_index():
    assert N.detect_index_page("الوضوء شرط لصحة الصلاة")["is_index"] is False


def test_index_detection_needs_text():
    assert N.detect_index_page("")["ok"] is False


def test_running_headers_are_detected():
    out = N.repeated_headings([{"page": 1, "heading": "الفقه"},
                               {"page": 2, "heading": "الفقه"},
                               {"page": 3, "heading": "الفقه"}])
    assert out["running_headers"]


def test_distinct_headings_pass():
    out = N.repeated_headings([{"page": 1, "heading": "العبادات"},
                               {"page": 2, "heading": "المعاملات"}])
    assert out["running_headers"] == {}


def test_heading_check_needs_headings():
    assert N.repeated_headings([])["ok"] is False


def test_a_two_column_page_is_read_column_by_column():
    out = N.detect_columns({"columns": 2})
    assert out["order"] == "عمود بعمود"


def test_a_single_column_page_reads_normally():
    assert N.detect_columns({"columns": 1})["order"] == "عادي"


def test_an_invalid_column_count_is_refused():
    assert N.detect_columns({"columns": 0})["ok"] is False


def test_every_result_shows_its_source():
    out = N.label_result_source({"source": "كتاب", "page": 3})
    assert out["ok"] is True and "كتاب" in out["label"]


def test_a_result_without_a_source_is_refused():
    assert N.label_result_source({"page": 3})["ok"] is False


def test_a_large_image_is_scaled_before_upload():
    out = N.adaptive_image_size({"kb": 1600})
    assert out["resize"] is True and out["scale"] < 1


def test_a_small_image_is_uploaded_as_is():
    assert N.adaptive_image_size({"kb": 100})["resize"] is False


def test_an_invalid_image_size_is_refused():
    assert N.adaptive_image_size({"kb": 0})["ok"] is False


def test_image_bytes_stay_out_of_the_database():
    out = N.store_outside_db({"path": "/files/a.jpg"})
    assert out["ok"] is True


def test_storing_bytes_in_the_database_is_blocked():
    out = N.store_outside_db({"path": "/files/a.jpg", "store_bytes_in_db": True})
    assert out["ok"] is False and out["blocked"] is True


def test_an_image_needs_a_path():
    assert N.store_outside_db({"store_bytes_in_db": False})["ok"] is False


def test_the_file_fingerprint_is_deterministic():
    a = N.file_fingerprint("bytes")["fingerprint"]
    b = N.file_fingerprint("bytes")["fingerprint"]
    assert a == b and len(a) == 16


def test_a_fingerprint_needs_content():
    assert N.file_fingerprint("")["ok"] is False


def test_a_known_fingerprint_is_a_duplicate():
    out = N.is_duplicate("abc", ["abc"])
    assert out["duplicate"] is True


def test_a_new_fingerprint_is_stored():
    assert N.is_duplicate("xyz", ["abc"])["duplicate"] is False


def test_duplicate_check_needs_a_fingerprint():
    assert N.is_duplicate("", [])["ok"] is False


def test_old_temp_files_are_cleaned():
    out = N.cleanup_temp([{"created": 0}], now=200000)
    assert out["ok"] is False and out["stale"] == 1


def test_fresh_temp_files_are_kept():
    out = N.cleanup_temp([{"created": 1000}], now=2000)
    assert out["ok"] is True


def test_cleanup_needs_files():
    assert N.cleanup_temp([], 0)["ok"] is False


def test_oversized_dimensions_are_refused():
    out = N.check_dimensions(4000, 3000)
    assert out["ok"] is False and out["too_large"] is True


def test_reasonable_dimensions_pass():
    assert N.check_dimensions(1200, 900)["ok"] is True


def test_invalid_dimensions_are_refused():
    assert N.check_dimensions(0, 900)["ok"] is False


def test_an_old_rejected_image_is_deleted():
    # now بالأيام
    out = N.rejected_retention({"rejected_at": 0}, now=10)
    assert out["delete"] is True


def test_a_recent_rejected_image_is_kept():
    out = N.rejected_retention({"rejected_at": 0}, now=3)
    assert out["delete"] is False


def test_rejected_retention_needs_an_image():
    assert N.rejected_retention({}, 0)["ok"] is False


def test_deleting_an_image_deletes_its_derivatives():
    out = N.delete_with_derivatives({"id": "img1"}, [{"image_id": "img1"}, {"image_id": "img1"}])
    assert out["derivatives"] == 2 and out["delete_all"] is True


def test_deleting_needs_an_image_id():
    assert N.delete_with_derivatives({}, [])["ok"] is False


def test_a_query_is_scoped_to_the_owner():
    assert N.ownership_filter("stu-1", "stu-1")["ok"] is True


def test_a_cross_owner_query_is_blocked():
    out = N.ownership_filter("stu-1", "stu-2")
    assert out["ok"] is False and out["blocked"] is True


def test_ownership_filter_needs_both_values():
    assert N.ownership_filter("", "stu-1")["ok"] is False


def test_ocr_starts_only_for_the_owner():
    out = N.check_attachment_ownership({"owner": "stu-1"}, "stu-1")
    assert out["ok"] is True


def test_ocr_is_blocked_for_a_foreign_attachment():
    out = N.check_attachment_ownership({"owner": "stu-1"}, "stu-2")
    assert out["ok"] is False and out["blocked"] is True


def test_an_unowned_attachment_cannot_be_processed():
    assert N.check_attachment_ownership({}, "stu-1")["ok"] is False


def test_ocr_jobs_are_isolated_per_message():
    out = N.isolate_ocr_jobs([{"message_id": "m1", "job_id": "j1"},
                              {"message_id": "m2", "job_id": "j2"}])
    assert out["ok"] is True and out["jobs"] == 2


def test_two_jobs_on_one_message_are_flagged():
    out = N.isolate_ocr_jobs([{"message_id": "m1", "job_id": "j1"},
                              {"message_id": "m1", "job_id": "j2"}])
    assert out["ok"] is False and out["mixed"] == ["m1"]


def test_ocr_isolation_needs_jobs():
    assert N.isolate_ocr_jobs([])["ok"] is False
