from kemet_ext import visual_math as M


def test_a_hard_drawing_is_saved_for_review():
    out = M.save_review_drawing("table.png", "جدول")
    assert out["saved"] is True and out["session"] == "مراجعة الرسوم"


def test_saving_needs_a_drawing():
    assert M.save_review_drawing("")["ok"] is False


def test_the_review_session_gathers_saved_drawings():
    out = M.review_session(["a.png", "b.png", "a.png"])
    assert out["count"] == 3 and out["quick"] is True


def test_an_empty_review_session_is_refused():
    assert M.review_session([])["ok"] is False


def test_figure_elements_are_collected_and_the_student_extracts_givens():
    out = M.figure_givens(["مثلث", "ارتفاع"])
    assert out["elements"] == ["مثلث", "ارتفاع"] and out["student_extracts_givens"] is True


def test_a_figure_without_elements_is_refused():
    assert M.figure_givens([])["ok"] is False


def test_the_auxiliary_line_hint_never_gives_the_full_solution():
    out = M.auxiliary_line_hint("fig.png", "ارسم عمودًا من الرأس")
    assert out["full_solution"] is False and out["hint"]


def test_a_hint_without_the_geometric_idea_is_refused():
    assert M.auxiliary_line_hint("fig.png", "")["ok"] is False


def test_a_hint_needs_the_figure():
    assert M.auxiliary_line_hint("", "فكرة")["ok"] is False


def test_both_axes_are_named_before_the_curve():
    out = M.graph_axes("الزمن", "خطي", "المسافة", "منتظم")
    assert out["before_curve"] is True and out["x"]["variable"] == "الزمن"


def test_an_unknown_axis_scale_is_refused():
    assert M.graph_axes("الزمن", "عشوائي", "المسافة", "خطي")["ok"] is False


def test_axes_need_variables():
    assert M.graph_axes("", "خطي", "", "خطي")["ok"] is False


def test_the_curve_is_split_into_intervals_the_student_describes():
    out = M.curve_intervals(["تزايد", "ثبات", "تناقص"])
    assert out["student_describes_each"] is True and len(out["intervals"]) == 3


def test_a_curve_needs_intervals():
    assert M.curve_intervals([])["ok"] is False


def test_the_text_is_merged_with_the_figure_notes():
    out = M.merge_text_and_figure("طول الضلع ٥", ["الزاوية قائمة"])
    assert out["student_links"] is True


def test_merging_needs_both_text_and_figure():
    assert M.merge_text_and_figure("نص", [])["ok"] is False


def test_solid_relations_count_planes_and_lines():
    out = M.solid_relations(2, 3, 1)
    assert out["planes"] == 2 and out["perpendicular"] == 3 and out["parallel"] == 1


def test_a_solid_needs_at_least_one_plane():
    assert M.solid_relations(0, 1, 1)["ok"] is False


def test_bad_relation_counts_are_refused():
    assert M.solid_relations("مجسم", 1, 1)["ok"] is False


def test_a_uniform_scale_is_not_suspect():
    out = M.check_scale("صفر", ["١", "١", "١"])
    assert out["uniform"] is True and out["suspect"] is False


def test_an_irregular_scale_is_flagged_before_any_value_is_read():
    out = M.check_scale("٥", ["١", "٢", "١"])
    assert out["suspect"] is True and out["before_values"] is True


def test_a_scale_needs_ticks():
    assert M.check_scale("صفر", [])["ok"] is False


def test_experiment_parts_are_named_then_linked_to_steps():
    out = M.experiment_parts(["أنبوب", "ميزان"])
    assert out["student_names_then_links"] is True


def test_an_experiment_picture_needs_parts():
    assert M.experiment_parts([])["ok"] is False


def test_two_states_are_compared_and_each_linked_to_the_question():
    out = M.two_states("أ", "ب")
    assert out["show_differences"] is True and out["link_each_to_ask"] is True


def test_comparing_states_needs_both():
    assert M.two_states("أ", "")["ok"] is False


def test_a_perpendicular_mark_becomes_a_relation():
    out = M.implicit_given(["⊥ بين الضلعين"])
    assert out["marks"][0]["relation"] == "تعامد" and out["to_relation"] is True


def test_a_parallel_mark_becomes_a_relation():
    assert M.implicit_given(["∥"])["marks"][0]["relation"] == "توازي"


def test_an_unrecognised_mark_stays_unknown():
    assert M.implicit_given(["☆"])["marks"][0]["relation"] == "غير معروف"


def test_no_marks_is_refused():
    assert M.implicit_given([])["ok"] is False


def test_a_path_is_traced_with_its_turning_points():
    out = M.trace_path(["أ", "ب", "ج", "د"])
    assert out["start"] == "أ" and out["end"] == "د" and out["turns"] == ["ب", "ج"]


def test_a_path_needs_two_points():
    assert M.trace_path(["أ"])["ok"] is False


def test_the_law_is_chosen_before_any_calculation():
    out = M.suitable_law("q.png", "قانون الجيوب")
    assert out["before_calculation"] is True and out["student_extracts_link"] is True


def test_choosing_a_law_needs_the_figure():
    assert M.suitable_law("")["ok"] is False


def test_two_curves_are_distinguished_and_compared_at_one_point():
    out = M.two_curves("أ", "ب", "عند ٣")
    assert out["student_compares"] is True and out["at_point"] == "عند ٣"


def test_two_curves_need_both_curves():
    assert M.two_curves("أ", "")["ok"] is False


def test_a_misleading_figure_points_back_to_the_givens():
    out = M.misleading_scale("fig.png")
    assert out["rely_on"] == ["المعطيات", "الرموز"] and out["ignore_appearance"] is True


def test_a_misleading_figure_warning_needs_the_figure():
    assert M.misleading_scale("")["ok"] is False
