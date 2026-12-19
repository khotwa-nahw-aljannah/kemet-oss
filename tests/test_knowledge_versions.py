from kemet_ext import knowledge_versions as K


def test_a_clean_summary_passes_the_review():
    assert K.shared_content_review("ملخص الوضوء: الشروط والفرائض")["ok"] is True


def test_a_phone_number_blocks_the_shared_summary():
    out = K.shared_content_review("تواصل معايا على 01012345678")
    assert out["ok"] is False and out["blocked"] is True


def test_an_email_blocks_the_shared_summary():
    assert K.shared_content_review("ابعت على ahmed@example.com")["ok"] is False


def test_the_owner_name_blocks_the_summary():
    out = K.shared_content_review("الملخص بتاع أحمد", owner_id="أحمد")
    assert out["ok"] is False


def test_an_empty_summary_is_refused():
    assert K.shared_content_review("")["ok"] is False


def test_a_sourced_entry_is_accepted():
    out = K.knowledge_pollution_guard({"text": "الوضوء شرط", "source": "المنهج"},
                                      ["المنهج"])
    assert out["ok"] is True


def test_a_personal_answer_cannot_enter_public_knowledge():
    out = K.knowledge_pollution_guard({"text": "إجابتي", "source": "المنهج", "personal": True},
                                      ["المنهج"])
    assert out["ok"] is False and "خاصة" in out["reason"]


def test_an_entry_without_a_source_is_rejected():
    assert K.knowledge_pollution_guard({"text": "حكم"}, [])["ok"] is False


def test_an_unapproved_source_is_rejected():
    out = K.knowledge_pollution_guard({"text": "حكم", "source": "مدونة"}, ["المنهج"])
    assert out["ok"] is False and "غير معتمد" in out["reason"]


def test_an_empty_entry_is_refused():
    assert K.knowledge_pollution_guard({}, [])["ok"] is False


def test_the_first_version_is_number_one():
    out = K.publish_version([{"text": "أ"}, {"text": "ب"}])
    assert out["version"] == 1 and out["count"] == 2


def test_the_next_version_increments():
    first = K.publish_version([{"text": "أ"}])
    second = K.publish_version([{"text": "أ"}], first)
    assert second["version"] == 2


def test_the_same_content_gets_the_same_digest():
    a = K.publish_version([{"text": "أ"}])["digest"]
    b = K.publish_version([{"text": "أ"}])["digest"]
    assert a == b


def test_changed_content_changes_the_digest():
    a = K.publish_version([{"text": "أ"}])["digest"]
    b = K.publish_version([{"text": "ب"}])["digest"]
    assert a != b


def test_no_entries_means_no_version():
    assert K.publish_version([])["ok"] is False


def test_an_answer_is_stamped_with_the_version():
    v = K.publish_version([{"text": "أ"}])
    out = K.stamp_answer({"text": "جواب"}, v)
    assert out["ok"] is True and out["answer"]["knowledge_version"] == 1


def test_an_answer_cannot_be_stamped_without_a_version():
    assert K.stamp_answer({"text": "جواب"}, {})["ok"] is False


def test_a_student_without_an_institution_is_refused():
    assert K.institution_scope({}, {"institution_id": "x"})["ok"] is False


def test_a_request_inside_the_students_institution_passes():
    out = K.institution_scope({"institution_id": "azhar-1"}, {"institution_id": "azhar-1"})
    assert out["ok"] is True


def test_a_cross_institution_request_is_refused():
    out = K.institution_scope({"institution_id": "azhar-1"}, {"institution_id": "azhar-2"})
    assert out["ok"] is False


def test_a_request_without_an_institution_uses_the_students():
    out = K.institution_scope({"institution_id": "azhar-1"}, {})
    assert out["ok"] is True and out["scope"] == "azhar-1"


def test_settings_for_the_right_system_are_applied():
    assert K.education_system_fit({"system": "أزهر"}, {"system": "أزهر"})["ok"] is True


def test_settings_for_another_system_are_blocked():
    out = K.education_system_fit({"system": "أزهر"}, {"system": "لغات"})
    assert out["ok"] is False and out["blocked"] is True


def test_an_unknown_system_is_refused():
    assert K.education_system_fit({"system": "فضائي"}, {"system": "أزهر"})["ok"] is False


def test_an_exact_curriculum_and_edition_match():
    out = K.curriculum_matrix({"curriculum": "فقه", "edition": "2024"},
                              [{"curriculum": "فقه", "edition": "2024"}])
    assert out["ok"] is True and out["exact"] is True


def test_the_right_curriculum_with_a_different_edition_needs_confirmation():
    out = K.curriculum_matrix({"curriculum": "فقه", "edition": "2024"},
                              [{"curriculum": "فقه", "edition": "2022"}])
    assert out["ok"] is False and "الطبعة" in out["verdict"]


def test_an_unknown_curriculum_is_reported():
    out = K.curriculum_matrix({"curriculum": "طب"}, [{"curriculum": "فقه", "edition": "2024"}])
    assert out["ok"] is False and out["near"] == []


def test_a_student_without_a_curriculum_is_refused():
    assert K.curriculum_matrix({}, [])["ok"] is False


def test_a_record_without_a_year_is_refused():
    assert K.academic_year_scope({}, "2024")["ok"] is False


def test_a_record_from_another_year_is_blocked():
    out = K.academic_year_scope({"academic_year": "2023"}, "2024")
    assert out["ok"] is False and out["blocked"] is True


def test_a_matching_year_passes():
    assert K.academic_year_scope({"academic_year": "2024"}, "2024")["ok"] is True


def test_a_record_with_no_requested_year_reports_its_own():
    out = K.academic_year_scope({"academic_year": "2024"}, "")
    assert out["ok"] is True and out["year"] == "2024"


def test_each_year_gets_its_own_series():
    out = K.year_trend([{"academic_year": "2023", "percent": 60},
                        {"academic_year": "2024", "percent": 80}])
    assert out["mixed"] is True and set(out["series"]) == {"2023", "2024"}


def test_one_year_is_a_single_series():
    out = K.year_trend([{"academic_year": "2024", "percent": 80}])
    assert out["mixed"] is False and out["series"]["2024"] == [80.0]


def test_records_without_a_year_fail_the_trend():
    assert K.year_trend([{"percent": 80}])["ok"] is False
