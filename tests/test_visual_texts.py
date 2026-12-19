from kemet_ext import visual_texts as V


def test_a_reading_error_is_logged_with_its_label():
    out = V.log_reading_error("خلط_العلة_بالحكم")
    assert out["ok"] is True and out["label"] == "خلط العلة بالحكم"
    assert out["remember"] is True


def test_a_missed_negation_is_a_known_reading_error():
    assert V.log_reading_error("إغفال_النفي")["label"] == "إغفال النفي"


def test_an_unknown_reading_error_is_refused():
    assert V.log_reading_error("نسيان_الاسم")["ok"] is False


def test_logging_needs_a_type():
    assert V.log_reading_error("")["ok"] is False


def test_table_columns_become_comparison_questions():
    out = V.table_to_comparisons(["الدولة", "السنة", "السبب"], "السنة")
    assert out["ok"] is True and out["criterion"] == "السنة"
    assert ("الدولة", "السنة") in out["pairs"]


def test_a_single_column_cannot_be_compared():
    assert V.table_to_comparisons(["الدولة"])["ok"] is False


def test_the_criterion_defaults_to_the_last_column():
    assert V.table_to_comparisons(["أ", "ب"])["criterion"] == "ب"


def test_a_historical_map_is_read_directions_first():
    out = V.historical_map("map.png", "فتح مصر")
    assert out["order"][0] == "الاتجاهات" and out["link_to_event"] is True


def test_reading_a_map_needs_an_image():
    assert V.historical_map("")["ok"] is False


def test_two_maps_are_compared_and_the_change_is_explained():
    out = V.compare_maps("a.png", "b.png")
    assert out["ask_reason_of_change"] is True and out["compare"] == ["الحدود", "المساحة", "الأسماء"]


def test_comparing_needs_both_maps():
    assert V.compare_maps("a.png", "")["ok"] is False


def test_a_diagram_is_traced_from_input_to_output():
    out = V.diagram_io(["الشمس", "التبخر", "السحاب", "المطر"])
    assert out["input"] == "الشمس" and out["output"] == "المطر"
    assert out["trace"][0] == {"from": "الشمس", "to": "التبخر"}
    assert out["trace"][-1]["to"] is None


def test_a_diagram_needs_stages():
    assert V.diagram_io([])["ok"] is False


def test_the_legend_is_read_before_any_symbol_question():
    out = V.map_legend_first("map.png", "الخط المتقطع")
    assert out["legend_first"] is True and out["ask_symbol_meaning"] is True


def test_a_legend_needs_the_map_image():
    assert V.map_legend_first("")["ok"] is False


def test_diagram_symbols_are_collected_once_each():
    out = V.diagram_symbols(["سهم", "سهم", "مربع"])
    assert out["symbols"] == ["سهم", "مربع"] and out["ask_each_meaning"] is True


def test_a_diagram_without_symbols_is_refused():
    assert V.diagram_symbols([])["ok"] is False


def test_a_similar_diagram_is_recalled_and_compared():
    out = V.recall_diagram(["مخطط دورة الماء"], "مخطط جديد")
    assert out["ask_similarities_and_differences"] is True


def test_recalling_needs_a_memory_match():
    assert V.recall_diagram([])["ok"] is False


def test_a_table_footnote_is_read_before_the_rows():
    out = V.table_footnote("الأرقام بملايين", 5)
    assert out["read_before_rows"] is True and out["test_effect"] is True


def test_a_footnote_needs_text():
    assert V.table_footnote("")["ok"] is False


def test_a_bad_row_count_is_refused():
    assert V.table_footnote("حاشية", "كثير")["ok"] is False
