from kemet_ext import lesson_flow as L


def test_lessons_remaining():
    assert L.lessons_remaining(8, 3)["remaining"] == 5
    assert L.lessons_remaining(8, 9)["over"] is True
    assert L.lessons_remaining("كثير", 1)["ok"] is False


def test_absence_reason():
    assert L.absence_reason(False)["absent"] is False
    assert L.absence_reason(True)["ok"] is False
    assert L.absence_reason(True, "مرضي")["reason"] == "مرضي"


def test_group_archive():
    rows = [{"group": "أ"}, {"group": "ب"}]
    out = L.group_archive(rows, "أ")
    assert out["current"] == 1 and out["archived"] == 1
    assert L.group_archive([], "أ")["ok"] is False


def test_location_change_requires_notice():
    assert L.location_change("حصة ٣", "قاعة ٢", True)["ok"] is True
    blocked = L.location_change("حصة ٣", "قاعة ٢", False)
    assert blocked["ok"] is False and blocked["blocked"] is True


def test_example_index_and_pages():
    idx = L.teacher_example_index([{"topic": "نحو", "text": "مثال ١"}])
    assert idx["index"]["نحو"] == ["مثال ١"]
    assert L.teacher_example_index([])["ok"] is False
    assert L.next_lesson_pages([12, 13])["pages"] == ["12", "13"]
    assert L.next_lesson_pages([])["ok"] is False


def test_margin_index_and_appendix():
    assert L.margin_notes_index([{"page": "١٢", "text": "تعليق"}])["index"]["١٢"] == ["تعليق"]
    assert L.margin_notes_index([])["index"] == {}
    assert L.appendix_dependency("ملحق", "الوحدة ١")["ok"] is False
    assert L.appendix_dependency("ملحق", "الوحدة ١", stated=True)["ok"] is True


def test_example_purpose():
    assert L.example_purpose("مثال ١", "مثال ١")["ok"] is True
    assert L.example_purpose("مثال ١", "مثال ٢")["ok"] is False
    out = L.example_purpose("مثال ١", "مثال ٢", "تطبيق", "استثناء")
    assert out["purpose"]["المدرس"] == "استثناء"


def test_edit_log_and_solved_diff():
    assert L.teacher_edit_log([])["latest"] is None
    log = L.teacher_edit_log([{"text": "أ"}, {"text": "ب"}])
    assert log["latest"] == "ب" and log["count"] == 2
    same = L.solved_steps_diff(["١", "٢"], ["١", "٢"])
    assert same["same_order"] is True
    reordered = L.solved_steps_diff(["١", "٢"], ["٢", "١"])
    assert reordered["same_set"] is True and reordered["same_order"] is False
    other = L.solved_steps_diff(["١", "٢"], ["٣"])
    assert other["same_set"] is False


def test_shared_topics_and_reliance():
    out = L.shared_topics(["أ", "ب"], ["ب", "ج"])
    assert out["shared"] == ["ب"] and out["only_a"] == ["أ"]
    assert L.shared_topics([], [])["ok"] is False
    assert L.reliance_log([])["log"] == []
    assert L.reliance_log([{"page": 3}])["count"] == 1


def test_name_dictionary_and_speakers():
    d = L.name_dictionary([{"heard": "الشافعي", "correct": "الشافعي"}])
    assert d["dictionary"]["الشافعي"] == "الشافعي"
    assert L.name_dictionary([])["dictionary"] == {}
    assert L.name_dictionary([{"heard": "أ"}])["ok"] is False
    ok = L.speaker_naming([{"speaker": "أ"}, {"speaker": "أ", "same_person": True}])
    assert ok["ok"] is True
    bad = L.speaker_naming([{"speaker": ""}, {"speaker": "أ", "same_person": True}])
    assert bad["ok"] is False and bad["unnamed"] == [1]


def test_audio_examples_and_session_diff():
    out = L.audio_examples("مثلاً كذا. ونقطة تانية.")
    assert out["examples"] == ["مثلاً كذا"]
    assert L.audio_examples("نقطة بلا توضيح.")["ok"] is False
    diff = L.session_diff(["أ"], ["أ", "ب"])
    assert diff["added"] == ["ب"] and diff["repeated"] == 1
    assert L.session_diff(["أ"], ["أ"])["added"] == []


def test_summary_lengths_and_scope():
    out = L.summary_lengths("محتوى الدرس كذا وكذا", 300)
    assert out["one_line"] and out["short"] and out["full"]
    assert L.summary_lengths("", 300)["ok"] is False
    assert L.task_scope("فردي")["ok"] is True
    assert L.task_scope("مشترك")["ok"] is False


def test_homework_kinds():
    assert L.oral_homework("تسميع سورة")["type"] == "شفهي"
    assert L.oral_homework("")["ok"] is False
    assert L.homework_place("البيت")["ok"] is True
    assert L.homework_place("الفصل")["ok"] is False
    q = L.homework_question("صفحة ١٢", "السؤال الثالث")
    assert "صفحة ١٢" in q["message"] and "السؤال الثالث" in q["message"]


def test_grade_log_and_duplicates():
    assert L.announced_grade_log([])["log"] == []
    bad = L.announced_grade_log([{"grade": ""}])
    assert bad["ok"] is False and bad["missing"] == [1]
    assert L.duplicate_homework(["س١"], ["س١"])["duplicate"] == ["س١"]
    assert L.duplicate_homework(["س١"], ["س٢"])["ok"] is True


def test_pdf_marked_missing_inquiries():
    assert L.pdf_homework(10, [2, 3])["pages"] == [2, 3]
    assert L.pdf_homework(10, [])["ok"] is False
    assert L.pdf_homework(10, [20])["ok"] is False
    marked = L.marked_questions(["1", "2", "3"], ["1", "3"])
    assert marked["required"] == ["1", "3"] and marked["optional"] == ["2"]
    assert L.marked_questions(["1"], [])["ok"] is False
    assert L.missing_homework_file(True, False)["blocked"] is True
    assert L.missing_homework_file(True, True)["ok"] is True
    assert L.missing_homework_file(False, False)["ok"] is True
    assert L.open_inquiries([{"answered": False}, {"answered": True}])["count"] == 1
