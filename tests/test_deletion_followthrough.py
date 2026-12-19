from kemet_ext import deletion_followthrough as F


def test_erasure_across_all_platforms_passes():
    out = F.cross_platform_erase([{"name": "telegram", "erased": True},
                                  {"name": "whatsapp", "erased": True}])
    assert out["ok"] is True and out["platforms"] == 2


def test_a_platform_with_leftover_data_is_named():
    out = F.cross_platform_erase([{"name": "telegram", "erased": True},
                                  {"name": "whatsapp", "erased": False}])
    assert out["ok"] is False and out["left"] == ["whatsapp"]


def test_erasure_needs_platforms():
    assert F.cross_platform_erase([])["ok"] is False


def test_deleted_records_are_excluded_from_stats():
    out = F.exclude_from_stats(["stu-1"], [{"student": "stu-1"}, {"student": "stu-2"}])
    assert out["kept"] == 1 and out["excluded"] == 1


def test_no_deleted_records_means_nothing_excluded():
    out = F.exclude_from_stats(["stu-9"], [{"student": "stu-1"}])
    assert out["excluded"] == 0


def test_data_tied_to_a_file_is_deleted():
    out = F.delete_by_file("img-1", [{"id": 1, "file": "img-1"}, {"id": 2, "file": "img-2"}])
    assert out["count"] == 1 and out["delete"] == [1]


def test_an_unknown_file_is_reported():
    assert F.delete_by_file("img-9", [{"id": 1, "file": "img-1"}])["ok"] is False


def test_a_file_id_is_required():
    assert F.delete_by_file("", [])["ok"] is False


def test_a_complete_erase_sends_the_notice():
    out = F.completion_notice({"memory_erased": True, "files_erased": True})
    assert out["ok"] is True and "ذاكرتك" in out["message"]


def test_a_partial_erase_does_not_send_the_notice():
    out = F.completion_notice({"memory_erased": True, "files_erased": False})
    assert out["ok"] is False and out["missing"] == ["الملفات"]


def test_a_completion_notice_needs_a_report():
    assert F.completion_notice({})["ok"] is False


def test_a_deleted_item_in_the_suggestions_is_caught():
    out = F.no_deleted_in_suggestions([{"id": 1}, {"id": 2}], [2])
    assert out["ok"] is False and out["leaked"] == [2]


def test_clean_suggestions_pass():
    assert F.no_deleted_in_suggestions([{"id": 1}], [2])["ok"] is True


def test_suggestions_are_required():
    assert F.no_deleted_in_suggestions([], [])["ok"] is False


def test_a_confirmed_erase_closes_the_session():
    out = F.auto_close_after_erase(True)
    assert out["closed"] is True and out["clear_context"] is True


def test_an_unconfirmed_erase_keeps_the_session():
    assert F.auto_close_after_erase(False)["closed"] is False
