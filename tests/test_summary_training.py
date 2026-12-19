from kemet_ext import summary_training as T


def test_essay_unity_is_checked_from_the_conclusion():
    out = T.essay_unity_from_end("وهكذا يبقى العمل الحر يحتاج تنظيمًا", "العمل الحر خيار جديد")
    assert out["unity"] is True and out["shared_with_opening"]


def test_a_conclusion_needs_text():
    assert T.essay_unity_from_end("")["ok"] is False


def test_a_paragraph_is_titled_within_the_word_limit():
    out = T.paragraph_title("العمل الحر يحتاج تنظيمًا واضحًا في كل يوم", 4)
    assert out["exact"] is False and len(out["title_draft"].split()) == 4


def test_a_title_limit_of_one_word_is_refused():
    assert T.paragraph_title("نص", 1)["ok"] is False


def test_summary_length_bands_are_declared():
    out = T.summary_lengths("نص طويل", ["ملخص قصير جدًا"])
    assert set(out["bands"]) == {"قصير", "متوسط", "طويل"}
    assert out["out_of_band"] == ["ملخص قصير جدًا"]


def test_a_summary_needs_a_source():
    assert T.summary_lengths("", [])["ok"] is False


def test_dropped_essentials_are_listed():
    out = T.dropped_essentials("العمل الحر يحتاج تنظيمًا", ["العمل الحر", "تنظيمًا", "دخلًا"])
    assert out["dropped"] == ["دخلًا"] and out["complete"] is False


def test_a_complete_summary_drops_nothing():
    out = T.dropped_essentials("العمل الحر يحتاج تنظيمًا", ["العمل الحر", "تنظيمًا"])
    assert out["complete"] is True


def test_unnecessary_details_are_counted():
    out = T.unnecessary_details("العمل الحر يحتاج تنظيمًا", ["العمل", "الحر"])
    assert out["lean"] is False and "تنظيمًا" in out["extra"]


def test_a_lean_summary_passes():
    out = T.unnecessary_details("العمل الحر", ["العمل", "الحر"])
    assert out["lean"] is True


def test_borrowed_terms_make_a_summary_dependent():
    out = T.independent_summary("هذا يوضح الأمر", ["الأمر"])
    assert out["needs_context"] is True and out["borrowed_terms"] == ["الأمر"]


def test_a_summary_without_borrowed_terms_stands_alone():
    out = T.independent_summary("العمل الحر يحتاج تنظيمًا", ["الأمر"])
    assert out["needs_context"] is False


def test_a_summary_that_loses_the_claim_is_flagged_as_changed():
    out = T.meaning_changed("كرة القدم رياضة جماعية", "العمل الحر يحتاج تنظيمًا واضحًا")
    assert out["changed"] is True


def test_a_faithful_summary_is_not_changed():
    out = T.meaning_changed("العمل الحر يحتاج تنظيمًا", "العمل الحر يحتاج تنظيمًا واضحًا")
    assert out["changed"] is False


def test_an_argumentative_summary_must_keep_both_sides():
    out = T.argumentative_summary(["مؤيد", "معارض"], "الرأي المؤيد فقط")
    assert out["missing_sides"] == ["معارض"] and out["balanced"] is False


def test_a_balanced_argumentative_summary_passes():
    out = T.argumentative_summary(["مؤيد", "معارض"], "فيه مؤيد وفيه معارض")
    assert out["balanced"] is True


def test_a_single_side_is_not_an_argument():
    assert T.argumentative_summary(["مؤيد"])["ok"] is False


def test_a_sharia_summary_keeps_its_elements_and_adds_no_ijtihad():
    out = T.sharia_summary("الحكم: الوجوب، العلة: المشقة", ["الحكم", "العلة", "الدليل"])
    assert out["missing"] == ["الدليل"] and out["no_ijtihad"] is True


def test_a_sharia_summary_needs_its_elements():
    assert T.sharia_summary("نص", [])["ok"] is False


def test_the_retention_ratio_is_computed():
    out = T.retention_ratio("العمل الحر يحتاج تنظيمًا", ["العمل الحر", "تنظيمًا", "دخلًا"])
    assert out["ratio"] == 0.67 and out["enough"] is True


def test_retention_needs_points():
    assert T.retention_ratio("ملخص", [])["ok"] is False


def test_scattered_points_are_unified():
    out = T.summary_from_scattered(["نقطة أولى", "نقطة ثانية"])
    assert out["unify"] is True and len(out["points"]) == 2


def test_one_point_is_not_scattered():
    assert T.summary_from_scattered(["نقطة"])["ok"] is False


def test_an_incomplete_summary_is_not_ready():
    out = T.summary_completeness("العمل الحر", ["العمل الحر", "تنظيم"])
    assert out["ready"] is False and out["missing"] == ["تنظيم"]


def test_a_complete_summary_is_ready():
    out = T.summary_completeness("العمل الحر وتنظيم", ["العمل الحر", "تنظيم"])
    assert out["ready"] is True


def test_staged_summarising_needs_two_stages():
    assert T.staged_summary(["مرحلة"])["ok"] is False


def test_staged_summarising_is_progressive():
    out = T.staged_summary(["فقرة", "قسم", "نص كامل"])
    assert out["progressive"] is True and len(out["stages"]) == 3


def test_an_opinion_marker_makes_the_summary_non_neutral():
    out = T.no_opinion("أظن أن العمل الحر أفضل", ["أظن", "أرى"])
    assert out["neutral"] is False and out["opinion_marks"] == ["أظن"]


def test_a_neutral_summary_passes():
    out = T.no_opinion("العمل الحر يحتاج تنظيمًا", ["أظن", "أرى"])
    assert out["neutral"] is True
