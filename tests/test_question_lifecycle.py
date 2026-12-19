from kemet_ext import question_lifecycle as L


def test_no_independent_review_means_no_independence_claim():
    assert L.context_independence({"stem": "س"}, [])["ok"] is False


def test_a_reviewer_who_could_not_answer_flags_hidden_context():
    out = L.context_independence({"stem": "س"}, [{"answered": False, "reason": "مش فاهم المطلوب"}])
    assert out["ok"] is False and out["stuck"] == 1


def test_a_standalone_question_passes():
    assert L.context_independence({"stem": "س"}, [{"answered": True}])["ok"] is True


def test_an_unknown_response_type_is_refused():
    assert L.response_type_matrix([{"id": "q1", "response_type": "؟"}])["ok"] is False


def test_the_response_distribution_is_reported():
    items = [{"id": "1", "response_type": "اختيار"}, {"id": "2", "response_type": "مقالي"}]
    out = L.response_type_matrix(items)
    assert out["ok"] is True and out["counts"]["مقالي"] == 1


def test_a_drift_from_the_editor_proportions_is_reported():
    items = [{"id": str(i), "response_type": "اختيار"} for i in range(10)]
    out = L.response_type_matrix(items, {"مقالي": 0.5})
    assert out["ok"] is False and "مقالي" in out["drift"]


def test_a_question_without_a_sharia_type_cannot_publish():
    assert L.sharia_type({})["blocked"] is True


def test_a_known_sharia_type_passes():
    assert L.sharia_type({"sharia_type": "فقه"})["ok"] is True


def test_diversity_counts_the_used_subtypes():
    out = L.sharia_diversity([{"sharia_type": "فقه"}, {"sharia_type": "لغة"}])
    assert out["counts"] == {"فقه": 1, "لغة": 1}


def test_an_unknown_sharia_subtype_is_refused():
    assert L.sharia_diversity([{"sharia_type": "طب"}])["ok"] is False


def test_an_incomplete_edition_identity_is_refused():
    out = L.edition_identity({"publisher": "دار", "year": 2020})
    assert out["ok"] is False and "digest" in out["missing"]


def test_a_complete_edition_identity_passes():
    out = L.edition_identity({"publisher": "دار", "year": 2020, "file_id": "f1", "digest": "abc"})
    assert out["ok"] is True


def test_the_digest_is_stable_sha256():
    assert L.source_digest("نص") == L.source_digest("نص")
    assert len(L.source_digest("نص")) == 64


def test_a_changed_source_file_is_not_a_match():
    out = L.compare_digest(L.source_digest("قديم"), "جديد")
    assert out["ok"] is False and out["review"] is True


def test_a_matching_source_file_passes():
    assert L.compare_digest(L.source_digest("نص"), "نص")["ok"] is True


def test_a_paragraph_changed_after_approval_is_reported():
    out = L.paragraph_snapshot("النص الجديد", "النص القديم")
    assert out["ok"] is False and out["review"] is True


def test_an_unchanged_paragraph_passes():
    assert L.paragraph_snapshot("النص", "النص")["ok"] is True


def test_a_missing_snapshot_is_refused():
    assert L.paragraph_snapshot("النص", "")["ok"] is False


def test_a_suspended_question_is_excluded_from_the_active_edition():
    out = L.validity_status({"status": "معلق", "edition": "v2"}, "v2")
    assert out["usable_in_bank"] is False


def test_a_valid_question_for_the_active_edition_is_included():
    out = L.validity_status({"status": "صالح", "edition": "v2"}, "v2")
    assert out["usable_in_bank"] is True


def test_a_valid_question_for_an_old_edition_is_excluded():
    assert L.validity_status({"status": "صالح", "edition": "v1"}, "v2")["usable_in_bank"] is False


def test_an_unknown_status_is_refused():
    assert L.validity_status({"status": "؟"}, "v2")["ok"] is False


def test_a_revision_without_a_reason_is_refused():
    out = L.revision_log({"id": "r1", "stem": "أ"}, {"id": "r2", "approved_at": "2026-12-01"})
    assert out["ok"] is False


def test_a_revision_without_an_approval_date_is_refused():
    out = L.revision_log({"id": "r1"}, {"id": "r2", "reason": "تصحيح خطأ"})
    assert out["ok"] is False


def test_a_documented_revision_keeps_the_previous_version():
    out = L.revision_log({"id": "r1", "stem": "أ"}, {"id": "r2", "stem": "ب",
                                                    "reason": "تصحيح خطأ",
                                                    "approved_at": "2026-12-01"})
    assert out["ok"] is True and out["previous"] == "r1"


def test_a_transition_without_content_match_is_blocked():
    assert L.paragraph_transition("p1", "p2", False, True)["blocked"] is True


def test_a_transition_without_position_match_is_blocked():
    assert L.paragraph_transition("p1", "p2", True, False)["blocked"] is True


def test_a_verified_transition_passes():
    assert L.paragraph_transition("p1", "p2", True, True)["ok"] is True


def test_a_deletion_without_a_decision_reference_is_refused():
    out = L.deletion_log({"date": "2026-12-01"})
    assert out["ok"] is False and out["missing"] == ["decision_ref"]


def test_a_documented_deletion_keeps_affected_questions_restorable():
    out = L.deletion_log({"decision_ref": "d-1", "date": "2026-12-01",
                          "affected_questions": ["q1"]})
    assert out["ok"] is True and out["restorable"] is True


def test_an_undisputed_question_is_not_blocked():
    assert L.contested_question({}, [])["blocked"] is False


def test_a_contested_question_without_reviews_is_blocked():
    out = L.contested_question({"contested": True}, [])
    assert out["ok"] is False and out["blocked"] is True


def test_a_contested_question_without_a_decision_stays_blocked():
    out = L.contested_question({"contested": True}, [{"reviewer": "r1"}])
    assert out["blocked"] is True and out["reviews"] == 1


def test_a_documented_decision_unblocks_the_question():
    out = L.contested_question({"contested": True, "decision": "اعتماد النسخة الثانية"},
                                [{"reviewer": "r1"}, {"reviewer": "r2"}])
    assert out["ok"] is True and out["blocked"] is False
