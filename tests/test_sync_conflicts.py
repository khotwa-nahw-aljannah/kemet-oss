from kemet_ext import sync_conflicts as S

KEY = {"1": "النية", "2": "الترتيب"}


def test_an_offline_batch_is_graded_with_notes():
    out = S.grade_offline_batch([{"q": 1, "answer": "النية"}, {"q": 2, "answer": "النية"}], KEY)
    assert out["ok"] is True and out["right"] == 1
    assert out["results"][1]["note"].startswith("الصح")


def test_a_question_without_a_key_is_not_graded():
    out = S.grade_offline_batch([{"q": 9, "answer": "س"}], KEY)
    assert out["ok"] is False and out["results"][0]["state"] == "بدون مفتاح"


def test_no_key_means_no_grading():
    assert S.grade_offline_batch([{"q": 1, "answer": "س"}], {})["ok"] is False


def test_no_answers_means_no_batch():
    assert S.grade_offline_batch([], KEY)["ok"] is False


def test_a_repeated_submission_is_ignored():
    out = S.dedupe_submission("a1", ["a1"])
    assert out["duplicate"] is True and "مكرر" in out["verdict"]


def test_a_new_submission_is_confirmed_once():
    out = S.dedupe_submission("a2", ["a1"])
    assert out["duplicate"] is False and "استُلمت" in out["confirm"]


def test_a_submission_without_an_id_cannot_be_deduped():
    assert S.dedupe_submission("", [])["ok"] is False


def test_the_resume_point_is_saved():
    out = S.save_resume_point({"lesson": "الوضوء", "position": 12})
    assert out["point"] == {"lesson": "الوضوء", "position": 12}


def test_a_resume_point_needs_both_fields():
    assert S.save_resume_point({"lesson": "الوضوء"})["ok"] is False


def test_the_resume_point_is_restored_exactly():
    out = S.resume_point({"lesson": "الوضوء", "position": 12})
    assert out["position"] == 12 and "12" in out["verdict"]


def test_no_resume_point_starts_from_the_beginning():
    assert S.resume_point({})["ok"] is False


def test_texts_sync_before_media():
    out = S.split_text_media_sync([{"kind": "text"}, {"kind": "image"}, {"kind": "text"}])
    assert len(out["first"]) == 2 and len(out["later"]) == 1


def test_text_only_sync_has_no_waiting_media():
    out = S.split_text_media_sync([{"kind": "text"}])
    assert out["later"] == [] and "مفيش صور" in out["verdict"]


def test_an_empty_sync_plan_fails():
    assert S.split_text_media_sync([])["ok"] is False


def test_only_the_final_edit_of_a_question_is_kept():
    out = S.coalesce_edits([{"q": 1, "text": "أ"}, {"q": 1, "text": "ب"}, {"q": 2, "text": "ج"}])
    assert out["final"][0]["text"] == "ب" and out["dropped"] == 1


def test_no_edits_fails():
    assert S.coalesce_edits([])["ok"] is False


def test_the_newest_version_wins():
    out = S.newest_wins({"text": "قديم", "ts": 10}, {"text": "جديد", "ts": 20})
    assert out["chosen"]["text"] == "جديد" and out["other"]["text"] == "قديم"


def test_a_same_time_conflict_needs_the_student():
    assert S.newest_wins({"text": "أ", "ts": 5}, {"text": "ب", "ts": 5})["ok"] is False


def test_a_missing_timestamp_blocks_auto_choice():
    assert S.newest_wins({"text": "أ"}, {"text": "ب", "ts": 5})["ok"] is False


def test_the_rejected_version_keeps_a_short_summary():
    out = S.keep_alternative({"text": "المعتمد"}, {"text": "النسخة القديمة اللي كتبتها"})
    assert out["ok"] is True and out["summary"].startswith("النسخة القديمة")


def test_keeping_an_alternative_needs_two_versions():
    assert S.keep_alternative({"text": "أ"}, {})["ok"] is False


def test_the_alternative_can_be_restored():
    out = S.restore_alternative({"text": "النسخة القديمة"})
    assert out["ok"] is True and out["chosen"]["text"] == "النسخة القديمة"


def test_an_empty_alternative_cannot_be_restored():
    assert S.restore_alternative({"text": ""})["ok"] is False


def test_independent_tasks_are_merged_and_conflicts_listed():
    local = [{"id": 1, "text": "مراجعة فقه"}, {"id": 2, "text": "حل نحو"}]
    remote = [{"id": 1, "text": "مراجعة فقه"}, {"id": 3, "text": "حفظ توحيد"}]
    out = S.merge_plan(local, remote)
    assert out["ok"] is True and out["conflicts"] == [] and out["added"] == 1


def test_a_real_task_conflict_is_surfaced():
    local = [{"id": 1, "text": "مراجعة فقه"}]
    remote = [{"id": 1, "text": "مراجعة نحو"}]
    out = S.merge_plan(local, remote)
    assert out["conflicts"] == ["1"]


def test_a_two_line_diff_names_the_core_difference():
    out = S.two_line_diff({"text": "الوضوء شرط لصحة الصلاة"}, {"text": "الوضوء سنة في الصلاة"})
    assert out["ok"] is True and out["line1"].startswith("في الأولى") and out["line2"].startswith("في التانية")


def test_identical_versions_have_no_core_difference():
    assert S.two_line_diff({"text": "نفس الكلام"}, {"text": "نفس  الكلام!"})["ok"] is False


def test_an_empty_version_has_no_diff():
    assert S.two_line_diff({"text": ""}, {"text": "كلام"})["ok"] is False


def test_the_conflict_reason_is_explained_in_daily_language():
    out = S.explain_conflict_plainly({"kind": "both_edited"})
    assert out["ok"] is True and "جهازين" in out["reason"]


def test_an_unknown_reason_is_not_invented():
    assert S.explain_conflict_plainly({"kind": "weird"})["ok"] is False


def test_both_versions_are_held_until_confirmation():
    out = S.hold_versions({"text": "أ"}, {"text": "ب"})
    assert out["ok"] is True and len(out["held"]) == 2 and out["resurface"] is True


def test_a_confirmed_choice_releases_the_versions():
    out = S.hold_versions({"text": "أ"}, {"text": "ب"}, confirmed=True)
    assert out["held"] == []


def test_holding_needs_two_versions():
    assert S.hold_versions({"text": "أ"}, {})["ok"] is False


def test_the_same_text_with_different_spacing_is_not_a_conflict():
    out = S.is_real_conflict("الوضوء شرط لصحة الصلاة", "الوضوء  شرط لصحة الصلاة!")
    assert out["conflict"] is False


def test_a_real_difference_is_a_conflict():
    assert S.is_real_conflict("الوضوء شرط", "الوضوء سنة")["conflict"] is True


def test_a_simple_choice_is_one_line():
    out = S.simple_choice_prompt({"text": "أ"}, {"text": "ب"})
    assert out["prompt"] == "اكتب ١ أو ٢" and len(out["options"]) == 2


def test_a_simple_choice_needs_two_versions():
    assert S.simple_choice_prompt({"text": "أ"}, {})["ok"] is False


def test_choosing_one_applies_immediately():
    out = S.apply_choice("١", {"text": "أ"}, {"text": "ب"})
    assert out["ok"] is True and out["chosen"]["text"] == "أ"


def test_choosing_two_applies_immediately():
    out = S.apply_choice("2", {"text": "أ"}, {"text": "ب"})
    assert out["chosen"]["text"] == "ب"


def test_an_invalid_choice_is_refused():
    assert S.apply_choice("3", {"text": "أ"}, {"text": "ب"})["ok"] is False


def test_technical_ids_become_plain_labels():
    out = S.humanize_meta([{"tag": "latest", "id": "v-93f2", "ts": 1734}, {"tag": "offline"}])
    assert out["labels"][0]["label"] == "التعديل الأخير"
    assert out["labels"][1]["label"] == "النسخة المكتوبة أثناء انقطاع النت"


def test_no_meta_means_nothing_to_hide():
    assert S.humanize_meta([])["ok"] is False
