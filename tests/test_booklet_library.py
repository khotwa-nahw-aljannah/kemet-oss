from kemet_ext import booklet_library as B


def test_extracted_cover_data_is_previewed_first():
    out = B.import_cover("فقه", "أستاذ محمود", "الوضوء والصلاة")
    assert out["created"] is False and out["needs_confirmation"] is True


def test_confirmed_cover_data_creates_the_booklet():
    out = B.import_cover("فقه", "أستاذ محمود", "الوضوء والصلاة", confirmed=True)
    assert out["created"] is True and out["title"] == "الوضوء والصلاة"


def test_confirmation_needs_a_material():
    assert B.import_cover("", "أستاذ", "عنوان", confirmed=True)["ok"] is False


def test_a_version_records_its_number_and_print_date():
    out = B.version("٢", "١٤٤٧")
    assert out["version"] == "٢" and out["print_date"] == "١٤٤٧"


def test_a_version_needs_an_identifier():
    assert B.version("")["ok"] is False


def test_the_newest_version_is_shown_and_old_ones_kept():
    out = B.newest_version(["١", "٢", "٣"])
    assert out["newest"] == "٣" and out["kept"] is True


def test_comparing_editions_shows_changed_pages():
    out = B.compare_editions(["نفس", "قديم"], ["نفس", "جديد"])
    assert out["same_pages"] == [1] and out["changed_pages"] == [2]


def test_comparison_needs_both_editions():
    assert B.compare_editions([], ["نص"])["ok"] is False


def test_a_page_map_indexes_topics_to_ranges():
    out = B.page_map([{"topic": "الطهارة", "start": "١", "end": "١٠"}])
    assert out["index"]["الطهارة"] == "١-١٠"


def test_a_page_map_needs_valid_ranges():
    assert B.page_map([{"topic": "الطهارة", "start": "١"}])["ok"] is False


def test_teacher_units_carry_their_page_ranges():
    out = B.teacher_units([{"name": "الوحدة الأولى", "start": "١", "end": "٨"}])
    assert out["by_teacher"] is True and out["units"][0]["name"] == "الوحدة الأولى"


def test_a_teacher_unit_without_its_range_is_refused():
    assert B.teacher_units([{"name": "الوحدة", "start": "١"}])["ok"] is False


def test_a_page_source_is_shown_when_opened():
    out = B.page_source("ملزمة المدرس", "ملزمة")
    assert out["shown_on_open"] is True and out["kind"] == "ملزمة"


def test_a_page_without_a_source_is_refused():
    assert B.page_source("")["ok"] is False


def test_a_teacher_note_stays_in_its_own_layer():
    out = B.teacher_note("النية شرط")
    assert out["merged_with_text"] is False and out["text"].startswith(B.NOTE_PREFIX)


def test_an_empty_note_is_refused():
    assert B.teacher_note("")["ok"] is False


def test_memorised_pages_are_tied_to_teacher_and_booklet():
    out = B.memorize_pages(["٤", "٥"], "أستاذ محمود", "ملزمة الفقه")
    assert out["pages"] == ["٤", "٥"] and out["teacher"] == "أستاذ محمود"


def test_memorised_pages_need_the_booklet():
    assert B.memorize_pages(["٤"], "أستاذ", "")["ok"] is False


def test_missing_parts_of_a_booklet_are_listed():
    out = B.incomplete_parts(["الجزء ١"], ["الجزء ١", "الجزء ٢"])
    assert out["missing"] == ["الجزء ٢"] and out["complete"] is False


def test_a_complete_set_of_parts_is_complete():
    out = B.incomplete_parts(["الجزء ١", "الجزء ٢"], ["الجزء ١", "الجزء ٢"])
    assert out["complete"] is True


def test_expected_parts_are_required():
    assert B.incomplete_parts(["١"], [])["ok"] is False


def test_a_sheet_is_attached_to_its_unit():
    out = B.attach_sheet("الوحدة الأولى", "ورقة الأسئلة", "١٢")
    assert out["attachment"] is True and out["unit"] == "الوحدة الأولى"


def test_a_sheet_needs_its_unit():
    assert B.attach_sheet("", "ورقة")["ok"] is False


def test_a_teachers_questions_get_their_own_section():
    out = B.question_source("المدرس", "اذكر شروط الوضوء")
    assert out["own_section"] is True


def test_a_books_questions_do_not_go_in_the_teachers_section():
    out = B.question_source("الكتاب", "سؤال")
    assert out["own_section"] is False


def test_a_question_needs_a_source():
    assert B.question_source("", "سؤال")["ok"] is False


def test_a_teachers_library_groups_by_subject_year_and_chapter():
    out = B.teacher_library("أستاذ محمود", [
        {"title": "ملزمة فقه", "subject": "فقه", "year": "٢٠٢٦", "chapter": "الطهارة"},
        {"title": "ملزمة فقه ٢", "subject": "فقه", "year": "٢٠٢٦", "chapter": "الطهارة"},
    ])
    assert len(out["groups"]) == 1 and len(list(out["groups"].values())[0]) == 2


def test_a_library_needs_the_teacher():
    assert B.teacher_library("", [])["ok"] is False


def test_one_booklet_is_the_main_one():
    out = B.main_booklet("ملزمة الفقه", ["ورقة إضافات"])
    assert out["primary"] == "ملزمة الفقه" and out["extras"] == ["ورقة إضافات"]


def test_the_main_booklet_cannot_be_its_own_extra():
    assert B.main_booklet("ملزمة", ["ملزمة"])["ok"] is False


def test_the_coverage_log_keeps_explained_and_remaining_apart():
    out = B.coverage_log("الصفحة ١٢", "٤٠")
    assert out["explained_upto"] == "الصفحة ١٢" and out["explained_and_remaining_separate"] is True


def test_the_coverage_log_needs_a_range():
    assert B.coverage_log("")["ok"] is False


def test_a_question_keeps_its_page_and_number():
    out = B.question_origin("١٥", "٣", "ملزمة.pdf")
    assert out["page"] == "١٥" and out["question_no"] == "٣" and out["openable"] is True


def test_a_question_origin_needs_its_number():
    assert B.question_origin("١٥", "")["ok"] is False


def test_a_file_from_the_teacher_is_trusted():
    out = B.approval_state("صادر عن المدرس")
    assert out["trusted"] is True


def test_a_shared_file_is_not_trusted():
    assert B.approval_state("منقول")["trusted"] is False


def test_an_unknown_approval_state_is_refused():
    assert B.approval_state("مجهول المصدر")["ok"] is False


def test_page_notes_are_grouped_by_page():
    out = B.page_notes([{"page": "٤", "note": "أ"}, {"page": "٤", "note": "ب"}])
    assert len(out["by_page"]["٤"]) == 2


def test_page_notes_need_a_page():
    assert B.page_notes([{"note": "أ"}])["ok"] is False


def test_an_old_year_booklet_is_hidden_from_the_current_list():
    out = B.academic_year("٢٠٢٤", "٢٠٢٦")
    assert out["in_current_list"] is False


def test_a_current_year_booklet_is_listed():
    assert B.academic_year("٢٠٢٦", "٢٠٢٦")["in_current_list"] is True


def test_a_booklet_needs_its_academic_year():
    assert B.academic_year("")["ok"] is False


def test_a_booklet_is_linked_to_the_textbook():
    out = B.link_textbook("كتاب الفقه", "الوحدة الأولى", "١٢")
    assert out["book"] == "كتاب الفقه" and out["page"] == "١٢"


def test_linking_needs_the_textbook():
    assert B.link_textbook("")["ok"] is False


def test_an_out_of_scope_topic_is_flagged_not_deleted():
    out = B.extra_topic("موضوع زائد", in_book_scope=False)
    assert out["needs_review"] is True and out["auto_delete"] is False


def test_an_in_scope_topic_needs_no_review():
    assert B.extra_topic("موضوع", in_book_scope=True)["needs_review"] is False


def test_topics_missing_from_the_booklet_are_listed():
    out = B.missing_topic(["الطهارة", "الصلاة"], ["الطهارة"])
    assert out["missing"] == ["الصلاة"]


def test_comparison_needs_book_titles():
    assert B.missing_topic([], ["الطهارة"])["ok"] is False


def test_different_terms_need_a_meaning_check():
    out = B.term_mapping("الحدث", "الخبث", same_meaning=False)
    assert out["needs_check"] is True


def test_matching_terms_need_no_check():
    assert B.term_mapping("الحدث", "الحدث")["needs_check"] is False
