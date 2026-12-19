from kemet_ext import grading_ops as O


def test_reordering_keeps_the_grade_stable():
    out = O.reorder_stability([7, 7.5, 7])
    assert out["stable"] is True


def test_a_grade_that_moves_with_order_is_unstable():
    out = O.reorder_stability([5, 8])
    assert out["stable"] is False


def test_stability_needs_two_versions():
    assert O.reorder_stability([7])["ok"] is False


def test_coverage_is_measured_regardless_of_length():
    out = O.coverage_over_length(["الفكرة", "الدليل"], "الفكرة فقط مع حشو طويل")
    assert out["ratio"] == 0.5 and out["ignore_length"] is True


def test_full_coverage_is_focused():
    out = O.coverage_over_length(["الفكرة"], "الفكرة")
    assert out["focused"] is True


def test_coverage_needs_required_elements():
    assert O.coverage_over_length([], "إجابة")["ok"] is False


def test_a_surface_copy_is_detected():
    out = O.copied_with_surface_change("العمل الحر يحتاج تنظيمًا واضحًا",
                                       "العمل الحر يحتاج تنظيمًا واضحًا", False)
    assert out["surface_copy"] is True and out["application_checked_separately"] is True


def test_without_a_source_the_copy_check_asks_for_one():
    out = O.copied_with_surface_change("نص")
    assert out["ask_source"] is True


def test_pages_are_ordered_and_gaps_flagged():
    out = O.page_order([3, 1, 2])
    assert out["ordered"] == [1, 2, 3] and out["was_ordered"] is False


def test_a_gap_in_page_numbers_asks_for_confirmation():
    out = O.page_order([1, 3])
    assert out["gaps"] == [2] and out["ask_confirmation"] is True


def test_an_unknown_direction_is_refused():
    assert O.writing_direction("مائل")["ok"] is False


def test_a_mixed_direction_needs_confirmation():
    out = O.writing_direction("مختلط", "عينة")
    assert out["needs_confirmation"] is True and out["check_sequence"] is True


def test_two_readings_show_only_the_differing_words():
    out = O.two_readings("العمل الحر مفيد", "العمل الحر خطير")
    assert out["differing_words"] == ["مفيد"] and out["show_only_differences"] is True


def test_identical_readings_agree():
    out = O.two_readings("نص", "نص")
    assert out["agree"] is True


def test_two_readings_are_required():
    assert O.two_readings("نص", "")["ok"] is False


def test_mixed_script_segments_keep_their_positions():
    out = O.mixed_script([{"kind": "عربي", "text": "س"}, {"kind": "عددي", "text": "٣"}])
    assert out["keep_positions"] is True and set(out["kinds"]) == {"عربي", "عددي"}


def test_an_invalid_segment_kind_is_refused():
    out = O.mixed_script([{"kind": "شكل", "text": "x"}])
    assert out["ok"] is False and out["index"] == 0


def test_line_breaks_may_change_the_meaning():
    out = O.sentence_join("جملة أولى\nجملة ثانية")
    assert out["line_breaks"] == 1 and out["meaning_changes_with_split"] is True


def test_a_slow_provider_triggers_a_route_switch():
    out = O.slow_provider([{"provider": "أ", "ms": 900}, {"provider": "ب", "ms": 100}], 500)
    assert out["slow"] == ["أ"] and out["switch_route"] is True


def test_a_speed_limit_is_required():
    assert O.slow_provider([{"provider": "أ", "ms": 10}], 0)["ok"] is False


def test_a_switch_log_needs_a_reason():
    assert O.log_switch("مزود أ")["ok"] is False


def test_a_complete_switch_log_records_the_alternative_and_result():
    out = O.log_switch("مزود أ", "تأخر", "مزود ب", "نجح")
    assert out["complete"] is True


def test_a_stale_reference_warns_instead_of_showing_the_old_report():
    out = O.evidence_validity("ص١٢", "الإصدار ٢", False)
    assert out["show_old_report"] is False and out["warn_stale"] is True


def test_a_valid_reference_allows_the_report():
    out = O.evidence_validity("ص١٢", "الإصدار ٢", True)
    assert out["show_old_report"] is True


def test_an_objection_is_linked_to_its_item_id_only():
    out = O.objection("ITEM-12", "الدرجة غير عادلة")
    assert out["linked_to_item"] is True and out["reinterpret_report"] is False


def test_an_objection_needs_an_item_id():
    assert O.objection("")["ok"] is False


def test_counter_evidence_is_attached_and_rechecked():
    out = O.counter_evidence("ITEM-12", "مقتطف النص", "نص الشاهد")
    assert out["recheck"] is True and out["attached"] is True


def test_an_unknown_counter_evidence_kind_is_refused():
    assert O.counter_evidence("ITEM-12", "فيديو", "x")["ok"] is False


def test_a_disputed_gold_answer_is_reopened():
    out = O.disputed_gold("G-1", "", True)
    assert out["reopen"] is True and out["needs_source"] is True


def test_an_undisputed_gold_answer_stays_closed():
    out = O.disputed_gold("G-1", "الكتاب المقرر")
    assert out["reopen"] is False and out["needs_source"] is False
